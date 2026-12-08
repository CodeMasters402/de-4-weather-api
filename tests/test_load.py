"""Unit tests for the DuckDB raw loader (in-memory database)."""

import duckdb

from de4 import load as db


def _rows():
    return [
        {"city_slug": "karachi", "city_name": "Karachi", "country": "Pakistan",
         "latitude": 24.86, "longitude": 67.01,
         "observed_at": "2026-12-08T00:00", "temperature_2m": 22.6,
         "relative_humidity_2m": 83, "precipitation_mm": 0.0,
         "weather_code": 0, "wind_speed_10m": 3.0,
         "fetched_at": "2026-12-08T22:00:00+00:00"},
        {"city_slug": "karachi", "city_name": "Karachi", "country": "Pakistan",
         "latitude": 24.86, "longitude": 67.01,
         "observed_at": "2026-12-08T01:00", "temperature_2m": 22.1,
         "relative_humidity_2m": 85, "precipitation_mm": 0.0,
         "weather_code": 1, "wind_speed_10m": 4.2,
         "fetched_at": "2026-12-08T22:00:00+00:00"},
    ]


def test_load_inserts_and_counts():
    con = duckdb.connect(":memory:")
    assert db.load_hourly(con, _rows()) == 2
    assert db.count_rows(con, db.RAW_TABLE) == 2
    assert db.per_city_counts(con) == [("karachi", 2)]


def test_load_is_idempotent():
    con = duckdb.connect(":memory:")
    db.load_hourly(con, _rows())
    assert db.load_hourly(con, _rows()) == 2
    assert db.count_rows(con, db.RAW_TABLE) == 2


def test_load_empty_batch_is_noop():
    con = duckdb.connect(":memory:")
    assert db.load_hourly(con, []) == 0
