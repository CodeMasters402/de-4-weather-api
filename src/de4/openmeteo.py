"""Open-Meteo client: fetch + parse hourly forecast data.

No API key needed. The forecast endpoint returns, per city, hourly arrays
for the past 2 days and the next 7 days (216 hourly records per city).
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

import requests

from .cities import City

BASE_URL = "https://api.open-meteo.com/v1/forecast"

HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
]

# Sane physical bounds — anything outside these is bad API data, not weather.
TEMP_MIN_C = -60.0
TEMP_MAX_C = 60.0
WIND_MAX_KMH = 300.0
HUMIDITY_MIN = 0
HUMIDITY_MAX = 100


def build_url(city: City, past_days: int = 2, forecast_days: int = 7) -> str:
    params = (
        f"latitude={city.latitude}&longitude={city.longitude}"
        f"&hourly={','.join(HOURLY_VARS)}"
        f"&past_days={past_days}&forecast_days={forecast_days}&timezone=auto"
    )
    return f"{BASE_URL}?{params}"


def fetch_city(city: City, session: requests.Session | None = None,
               retries: int = 3, backoff_seconds: float = 10.0) -> dict:
    """Fetch one city's forecast JSON, retrying on transient failures."""
    sess = session or requests.Session()
    url = build_url(city)
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = sess.get(url, timeout=30)
            resp.raise_for_status()
            return resp.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(backoff_seconds * attempt)
    raise RuntimeError(f"Open-Meteo request failed for {city.slug} "
                       f"after {retries} attempts: {last_error}")


def parse_hourly(city: City, payload: dict, fetched_at: datetime) -> list[dict]:
    """Flatten one city's hourly JSON into one row per hour.

    Rows with a missing temperature are dropped (a hole in the API data);
    the other fields are allowed to be null and are caught by Soda checks
    downstream if they go missing at scale.
    """
    hourly = payload.get("hourly") or {}
    times = hourly.get("time") or []
    temps = hourly.get("temperature_2m") or []
    humidity = hourly.get("relative_humidity_2m") or []
    precip = hourly.get("precipitation") or []
    codes = hourly.get("weather_code") or []
    wind = hourly.get("wind_speed_10m") or []
    # Seconds local time is ahead of UTC (e.g. 18000 for Asia/Karachi).
    # Needed to tell "now" from "forecast" in the city's own timezone.
    utc_offset = payload.get("utc_offset_seconds", 0) or 0

    n = len(times)
    if not (len(temps) == len(humidity) == len(precip)
            == len(codes) == len(wind) == n):
        raise ValueError(
            f"Open-Meteo hourly arrays have mismatched lengths for "
            f"{city.slug}: time={n}, temp={len(temps)}, humidity="
            f"{len(humidity)}, precip={len(precip)}, code={len(codes)}, "
            f"wind={len(wind)}")

    rows: list[dict] = []
    for i in range(n):
        temp = temps[i]
        if temp is None:
            continue
        rows.append({
            "city_slug": city.slug,
            "city_name": city.name,
            "country": city.country,
            "latitude": city.latitude,
            "longitude": city.longitude,
            "observed_at": times[i],
            "temperature_2m": float(temp),
            "relative_humidity_2m": humidity[i],
            "precipitation_mm": precip[i],
            "weather_code": codes[i],
            "wind_speed_10m": wind[i],
            "utc_offset_seconds": int(utc_offset),
            "fetched_at": fetched_at,
        })
    return rows


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
