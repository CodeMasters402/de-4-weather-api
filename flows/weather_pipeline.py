"""Prefect flow: Open-Meteo ingest -> dbt build -> Soda quality checks.

Run directly:  python flows/weather_pipeline.py
Or via make:   make run

The flow runs against the local ephemeral Prefect API (no server needed).
The daily schedule lives in prefect.yaml (deployment) and in
.github/workflows/daily.yml — GitHub Actions is the runner that actually
fires it every day, since this VM cannot keep a scheduler daemon alive.
"""

from __future__ import annotations

import os

# This VM's NO_PROXY contains bracketed IPv6 entries ([::1], [fd8b:...])
# which httpx cannot parse as URL patterns — Prefect's ephemeral server
# crashes on start with "Invalid port: ':1]'". The egress proxy itself
# (HTTP_PROXY/HTTPS_PROXY) must stay, so we only strip the IPv6 entries
# from NO_PROXY; 127.0.0.1/localhost still bypass the proxy, which is
# what the local Prefect server needs.
for _var in ("NO_PROXY", "no_proxy"):
    _val = os.environ.get(_var)
    if _val:
        os.environ[_var] = ",".join(
            p for p in _val.split(",") if ":" not in p)

import subprocess
import sys
from pathlib import Path

from prefect import flow, get_run_logger, task

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from de4 import load as db  # noqa: E402
from de4.cities import CITIES  # noqa: E402
from de4.openmeteo import fetch_city, parse_hourly, utcnow  # noqa: E402

VENV_BIN = PROJECT_ROOT / "venv" / "bin"


@task(retries=2, retry_delay_seconds=30)
def fetch_and_parse(city) -> list[dict]:
    logger = get_run_logger()
    payload = fetch_city(city)
    rows = parse_hourly(city, payload, utcnow())
    logger.info(f"{city.slug}: {len(rows)} hourly rows")
    return rows


@task
def load_raw(all_rows: list[list[dict]]) -> dict:
    logger = get_run_logger()
    rows = [r for batch in all_rows for r in batch]
    con = db.connect()
    try:
        inserted = db.load_hourly(con, rows)
        counts = dict(db.per_city_counts(con))
        total = db.count_rows(con, db.RAW_TABLE)
    finally:
        con.close()
    logger.info(f"Loaded {inserted} rows; raw table now holds {total}")
    return {"inserted": inserted, "total_raw": total, "per_city": counts}


@task
def run_dbt() -> str:
    logger = get_run_logger()
    result = subprocess.run(
        [str(VENV_BIN / "dbt"), "run",
         "--profiles-dir", "dbt", "--project-dir", "dbt"],
        cwd=PROJECT_ROOT, capture_output=True, text=True)
    logger.info(result.stdout[-2000:])
    if result.returncode != 0:
        logger.error(result.stderr[-2000:])
        raise RuntimeError(f"dbt run failed (exit {result.returncode})")
    return result.stdout


@task
def run_dbt_tests() -> str:
    logger = get_run_logger()
    result = subprocess.run(
        [str(VENV_BIN / "dbt"), "test",
         "--profiles-dir", "dbt", "--project-dir", "dbt"],
        cwd=PROJECT_ROOT, capture_output=True, text=True)
    logger.info(result.stdout[-2000:])
    if result.returncode != 0:
        logger.error(result.stderr[-2000:])
        raise RuntimeError(f"dbt test failed (exit {result.returncode})")
    return result.stdout


@task
def run_soda() -> str:
    """Soda scan. A failing check exits non-zero and fails the flow."""
    logger = get_run_logger()
    result = subprocess.run(
        [str(VENV_BIN / "soda"), "scan",
         "-d", "weather_duckdb", "-c", "configuration.yml", "checks.yml"],
        cwd=PROJECT_ROOT / "soda", capture_output=True, text=True)
    logger.info(result.stdout[-3000:])
    if result.returncode != 0:
        logger.error(result.stderr[-2000:])
        raise RuntimeError(
            f"Soda scan FAILED (exit {result.returncode}) — "
            "data-quality check(s) did not pass; see scan output above.")
    return result.stdout


@task
def summarize(load_result: dict) -> dict:
    con = db.connect()
    try:
        marts = {
            "mart_daily_city_summary": db.count_rows(
                con, "marts.mart_daily_city_summary"),
            "mart_city_current": db.count_rows(
                con, "marts.mart_city_current"),
            "stg_weather_hourly": db.count_rows(
                con, "staging.stg_weather_hourly"),
        }
        sample = con.execute(
            "SELECT city_slug, summary_date, avg_temperature_c, "
            "min_temperature_c, max_temperature_c, total_precipitation_mm, "
            "max_wind_speed_kmh, hours_count "
            "FROM marts.mart_daily_city_summary "
            "ORDER BY summary_date DESC, city_slug LIMIT 5").fetchall()
    finally:
        con.close()
    summary = {**load_result, "marts": marts,
               "sample_daily_summary": [list(r) for r in sample]}
    get_run_logger().info(f"Pipeline summary: {summary}")
    return summary


@flow(name="weather-pipeline")
def weather_pipeline() -> dict:
    batches = [fetch_and_parse(city) for city in CITIES]
    loaded = load_raw(batches)
    # Explicit wait_for chains: dbt reads the raw table, Soda reads the
    # marts — neither takes the previous step's output as an argument.
    dbt_out = run_dbt(wait_for=[loaded])
    test_out = run_dbt_tests(wait_for=[dbt_out])
    soda_out = run_soda(wait_for=[test_out])
    return summarize(loaded, wait_for=[soda_out])


if __name__ == "__main__":
    result = weather_pipeline()
    print("\n=== PIPELINE RESULT ===")
    for key, value in result.items():
        print(f"{key}: {value}")
