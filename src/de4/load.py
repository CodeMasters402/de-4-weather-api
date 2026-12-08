"""DuckDB raw layer: create schema/table and load hourly rows.

Idempotent: re-running the same batch deletes the (city, observed_at)
pairs it is about to insert, so a re-run never duplicates rows.
"""

from __future__ import annotations

import os
from datetime import datetime

import duckdb

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..",
                               "data", "weather.duckdb")


def _to_datetime(value) -> datetime:
    """Coerce an ISO-8601 string to datetime; pass datetimes through.

    DuckDB 1.0 cannot cast 'YYYY-MM-DDTHH:MM' strings to TIMESTAMP via
    bound parameters, so the conversion happens here, in Python.
    """
    if isinstance(value, str):
        return datetime.fromisoformat(value)
    return value


def db_path() -> str:
    """DuckDB file path; tests override it with DE4_DUCKDB_PATH."""
    return os.environ.get("DE4_DUCKDB_PATH") or os.path.abspath(DEFAULT_DB_PATH)


def connect(path: str | None = None) -> duckdb.DuckDBPyConnection:
    path = path or db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return duckdb.connect(path)


RAW_TABLE = "raw.raw_weather_hourly"

CREATE_RAW_SQL = f"""
CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS {RAW_TABLE} (
    city_slug VARCHAR NOT NULL,
    city_name VARCHAR NOT NULL,
    country VARCHAR NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    observed_at TIMESTAMP NOT NULL,
    temperature_2m DOUBLE,
    relative_humidity_2m INTEGER,
    precipitation_mm DOUBLE,
    weather_code INTEGER,
    wind_speed_10m DOUBLE,
    utc_offset_seconds INTEGER NOT NULL DEFAULT 0,
    fetched_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (city_slug, observed_at)
);
"""


def ensure_raw(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(CREATE_RAW_SQL)


def load_hourly(con: duckdb.DuckDBPyConnection, rows: list[dict]) -> int:
    """Upsert a batch of parsed hourly rows. Returns rows inserted."""
    if not rows:
        return 0
    ensure_raw(con)
    # Delete the exact keys we are about to insert (idempotent re-runs).
    keys = [(r["city_slug"], _to_datetime(r["observed_at"])) for r in rows]
    con.execute("CREATE OR REPLACE TEMP TABLE _upsert_keys "
                "(city_slug VARCHAR, observed_at TIMESTAMP)")
    con.executemany("INSERT INTO _upsert_keys VALUES (?, ?)", keys)
    con.execute(f"DELETE FROM {RAW_TABLE} r USING _upsert_keys k "
                "WHERE r.city_slug = k.city_slug "
                "AND r.observed_at = k.observed_at")
    params = [(
        r["city_slug"], r["city_name"], r["country"], r["latitude"],
        r["longitude"], _to_datetime(r["observed_at"]),
        r["temperature_2m"],
        r["relative_humidity_2m"], r["precipitation_mm"], r["weather_code"],
        r["wind_speed_10m"], r.get("utc_offset_seconds", 0),
        r["fetched_at"]) for r in rows]
    con.executemany(f"INSERT INTO {RAW_TABLE} VALUES "
                    "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", params)
    con.execute("DROP TABLE _upsert_keys")
    return len(rows)


def count_rows(con: duckdb.DuckDBPyConnection, table: str) -> int:
    return con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def per_city_counts(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    return con.execute(
        f"SELECT city_slug, COUNT(*) FROM {RAW_TABLE} "
        "GROUP BY city_slug ORDER BY city_slug").fetchall()
