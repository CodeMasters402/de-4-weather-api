"""Unit tests for the Open-Meteo parsing logic (no network needed)."""

from datetime import datetime, timezone

import pytest

from de4.cities import CITIES, CITY_BY_SLUG
from de4.openmeteo import build_url, fetch_city, parse_hourly


def test_city_list_has_ten_with_required_pakistani_cities():
    assert len(CITIES) == 10
    for slug in ("karachi", "lahore", "islamabad"):
        assert slug in CITY_BY_SLUG
    # No duplicate slugs or coordinates.
    assert len({c.slug for c in CITIES}) == 10
    assert len({(c.latitude, c.longitude) for c in CITIES}) == 10


def test_build_url_contains_city_and_variables():
    url = build_url(CITY_BY_SLUG["karachi"])
    assert "latitude=24.86" in url
    assert "longitude=67.01" in url
    assert "temperature_2m" in url
    assert "wind_speed_10m" in url
    assert "past_days=2" in url
    assert "forecast_days=7" in url


SAMPLE_PAYLOAD = {
    "latitude": 24.86,
    "longitude": 67.01,
    "timezone": "Asia/Karachi",
    "utc_offset_seconds": 18000,
    "hourly": {
        "time": ["2026-12-08T00:00", "2026-12-08T01:00", "2026-12-08T02:00"],
        "temperature_2m": [22.6, 22.1, None],
        "relative_humidity_2m": [83, 85, 86],
        "precipitation": [0.0, 0.0, 0.1],
        "weather_code": [0, 1, 2],
        "wind_speed_10m": [3.0, 4.2, 5.1],
    },
}


def test_parse_hourly_flattens_rows_and_drops_missing_temperature():
    city = CITY_BY_SLUG["karachi"]
    fetched = datetime(2026, 12, 8, 22, 0, tzinfo=timezone.utc)
    rows = parse_hourly(city, SAMPLE_PAYLOAD, fetched)
    # The third hour has no temperature -> dropped.
    assert len(rows) == 2
    first = rows[0]
    assert first["city_slug"] == "karachi"
    assert first["city_name"] == "Karachi"
    assert first["country"] == "Pakistan"
    assert first["observed_at"] == "2026-12-08T00:00"
    assert first["temperature_2m"] == 22.6
    assert first["relative_humidity_2m"] == 83
    assert first["precipitation_mm"] == 0.0
    assert first["weather_code"] == 0
    assert first["wind_speed_10m"] == 3.0
    assert first["utc_offset_seconds"] == 18000
    assert first["fetched_at"] == fetched


def test_parse_hourly_rejects_mismatched_arrays():
    city = CITY_BY_SLUG["lahore"]
    bad = {"hourly": {
        "time": ["2026-12-08T00:00", "2026-12-08T01:00"],
        "temperature_2m": [20.0],
        "relative_humidity_2m": [50, 55],
        "precipitation": [0.0, 0.0],
        "weather_code": [0, 0],
        "wind_speed_10m": [2.0, 3.0],
    }}
    with pytest.raises(ValueError, match="mismatched lengths"):
        parse_hourly(city, bad, datetime.now(timezone.utc))


def test_parse_hourly_empty_payload_returns_no_rows():
    city = CITY_BY_SLUG["tokyo"]
    assert parse_hourly(city, {}, datetime.now(timezone.utc)) == []
