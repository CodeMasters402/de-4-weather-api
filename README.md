# DE-4 — Weather API Ingestion Pipeline with Data Quality + CI/CD

A daily pipeline that pulls live weather from the **Open-Meteo API** (free,
no key) for **10 cities**, loads it into **DuckDB**, transforms it with
**dbt**, checks it with **Soda**, and runs on a schedule via
**GitHub Actions** — orchestrated end to end by **Prefect**.

## What it does

Every day at 06:00 UTC the pipeline:

1. **Ingests** current + forecast weather (past 2 days + next 7 days, hourly)
   for 10 cities — 2,160 rows per run.
2. **Transforms** the raw hours with dbt into a daily city summary and a
   current-conditions mart.
3. **Checks** the data with Soda — 29 checks. Any failure fails the whole
   run loudly (non-zero exit), so bad data never silently lands in the marts.
4. **Reports** row counts per city and a sample of the daily summary.

## Architecture

```mermaid
flowchart LR
    OM[Open-Meteo API\nforecast endpoint] --> PF[Prefect flow\nweather_pipeline]
    PF --> RAW[(DuckDB raw\nraw_weather_hourly)]
    RAW --> DBT[dbt\nstaging + marts]
    DBT --> SODA[Soda scan\n29 checks]
    SODA -->|fail| X[Pipeline fails\nnon-zero exit]
    SODA -->|pass| OK[Done]
    GH[GitHub Actions\ncron 06:00 UTC] --> PF
```

| Layer | Table | Rows (2026-12-08 run) |
|---|---|---|
| Raw | `raw.raw_weather_hourly` | 2,160 (216 per city) |
| Staging | `staging.stg_weather_hourly` | 2,160 |
| Mart | `marts.mart_daily_city_summary` | 90 (10 cities × 9 days) |
| Mart | `marts.mart_city_current` | 10 (one per city) |

## The 10 cities

| City | Country | Lat / Lon |
|---|---|---|
| Karachi | Pakistan | 24.86, 67.01 |
| Lahore | Pakistan | 31.52, 74.36 |
| Islamabad | Pakistan | 33.68, 73.05 |
| Dubai | United Arab Emirates | 25.20, 55.27 |
| London | United Kingdom | 51.51, -0.13 |
| Paris | France | 48.85, 2.35 |
| New York | United States | 40.71, -74.01 |
| Tokyo | Japan | 35.68, 139.69 |
| Singapore | Singapore | 1.35, 103.82 |
| Sydney | Australia | -33.87, 151.21 |

## Data-quality checks (Soda)

- **Raw:** row count > 1,500, no nulls in `city_slug` / `observed_at`,
  freshness of `fetched_at` < 30h.
- **Staging:** no nulls, no duplicate (city, hour), temperature −60…60 °C,
  wind 0…300 km/h.
- **Daily mart:** 80–100 rows, no duplicate (city, date), temperatures and
  wind in range, precipitation ≥ 0, ≥ 20 hours per day.
- **Current mart:** exactly 10 rows, one per city, no nulls, temperatures
  in range.

dbt adds 12 more structural tests (`not_null`, `unique`) on the staging
and mart models.

## Real run results (2026-12-08, live API)

- Ingested **2,160 rows** (216 per city), raw table 2,160 rows.
- dbt run: **3/3 models** built. dbt test: **12/12 passed**.
- Soda scan: **29/29 checks passed**.
- pytest: **9 passed** (8 unit + 1 end-to-end run against the live API).

Sample — daily summary, Karachi:

| date | avg °C | min °C | max °C | precip mm | max wind km/h |
|---|---|---|---|---|---|
| 2026-12-06 | 25.69 | 22.3 | 29.4 | 0.1 | 10.8 |
| 2026-12-07 | 23.24 | 19.2 | 27.3 | 0.0 | 10.8 |
| 2026-12-08 | 23.70 | 20.5 | 27.3 | 0.0 | 11.5 |
| 2026-12-09 | 23.54 | 20.0 | 27.1 | 0.0 | 11.5 |
| 2026-12-10 | 25.01 | 23.0 | 27.9 | 0.0 | 15.7 |

Sample — current conditions at run time (2026-12-08 17:21 UTC):

| city | local time | temp °C | humidity % | wind km/h |
|---|---|---|---|---|
| Karachi | 22:00 | 22.6 | 83 | 3.0 |
| Lahore | 22:00 | 13.3 | 76 | 5.4 |
| Islamabad | 22:00 | 9.0 | 63 | 3.3 |
| London | 17:00 | 9.1 | 78 | 7.2 |
| Tokyo | 02:00 (+1d) | 11.0 | 91 | 2.5 |

## Project layout

```text
de-4-weather-api/
├── src/de4/               # cities.py, openmeteo.py (client+parse), load.py (DuckDB)
├── flows/weather_pipeline.py   # Prefect flow: ingest -> dbt -> dbt test -> Soda
├── dbt/                   # dbt project (staging + marts, schema tests)
├── soda/                  # Soda configuration.yml + checks.yml (29 checks)
├── tests/                 # pytest: parsing, loader, end-to-end pipeline run
├── prefect.yaml           # Prefect deployment (daily 06:00 UTC)
├── .github/workflows/daily.yml  # GitHub Actions: daily cron + on push
├── Makefile
└── requirements.txt       # pinned
```

## Run it locally

```bash
make setup     # create venv + install pinned deps
make run       # full pipeline: ingest -> dbt -> dbt test -> Soda
make dbt-run   # dbt run only
make soda-scan # Soda scan only
make test      # pytest suite (incl. one live-API end-to-end run)
```

Requirements: Python 3.12, no API key, no Docker, no secrets.
The warehouse is a local file: `data/weather.duckdb` (gitignored).

## CI/CD

`.github/workflows/daily.yml` runs on a cron (`0 6 * * *` UTC), on push
to `main`, and on manual dispatch. It installs the pinned dependencies,
runs the unit tests, then runs the full pipeline. The Prefect deployment
(`prefect.yaml`) declares the same daily 06:00 UTC schedule for a live
Prefect server; GitHub Actions is the runner that actually fires daily,
since no scheduler daemon runs here.

## Gotchas found while building

- **Soda caps DuckDB at < 1.1.0**, so the project pins `duckdb==1.0.0`
  (dbt-duckdb 1.11 accepts it). Soda 3.5.6 also needs
  `setuptools==69.5.1`: it imports `distutils`, removed in Python 3.12.
- **dbt-duckdb resolves `path:` relative to the working directory**, not
  the project dir — always run dbt from the project root.
- **dbt-duckdb prefixes custom schemas** (`main_marts`) unless a
  `generate_schema_name` macro overrides it (see `dbt/macros/`).
- **Prefect's ephemeral server crashes on this VM's `NO_PROXY`** (bracketed
  IPv6 entries break httpx URL parsing); the flow strips IPv6 entries
  from `NO_PROXY` at import time. The egress proxy itself is untouched.
- **`mart_city_current` first showed the end of the forecast**, not "now":
  it now filters `observed_at` to the current time in each city's own
  timezone using the API's `utc_offset_seconds`.
- **DuckDB 1.0 can't cast `'2026-12-08T00:00'` strings to TIMESTAMP**
  via bound parameters — the loader converts to `datetime` in Python.

## What I would improve next

- Alerting (email/Slack) when a Soda check fails, instead of only a
  failed Actions run.
- Backfill command for a date range, and a longer history (Open-Meteo
  archive API) for trend analysis.
- A small Streamlit dashboard over the marts (daily temperature trends
  per city, hottest/coldest city of the day).
- Store the DuckDB file as a versioned artifact (e.g. weekly Parquet
  export) so history survives a fresh checkout.
