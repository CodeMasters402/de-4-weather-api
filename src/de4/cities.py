"""The 10 cities tracked by the pipeline.

Three Pakistani cities (the brief's requirement) plus seven major world
cities chosen for timezone and hemisphere spread, so the daily summary
always covers night/day and summer/winter somewhere.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class City:
    slug: str
    name: str
    country: str
    latitude: float
    longitude: float
    timezone: str


CITIES: list[City] = [
    City("karachi", "Karachi", "Pakistan", 24.86, 67.01, "Asia/Karachi"),
    City("lahore", "Lahore", "Pakistan", 31.52, 74.36, "Asia/Karachi"),
    City("islamabad", "Islamabad", "Pakistan", 33.68, 73.05, "Asia/Karachi"),
    City("dubai", "Dubai", "United Arab Emirates", 25.20, 55.27, "Asia/Dubai"),
    City("london", "London", "United Kingdom", 51.51, -0.13, "Europe/London"),
    City("paris", "Paris", "France", 48.85, 2.35, "Europe/Paris"),
    City("new-york", "New York", "United States", 40.71, -74.01, "America/New_York"),
    City("tokyo", "Tokyo", "Japan", 35.68, 139.69, "Asia/Tokyo"),
    City("singapore", "Singapore", "Singapore", 1.35, 103.82, "Asia/Singapore"),
    City("sydney", "Sydney", "Australia", -33.87, 151.21, "Australia/Sydney"),
]

CITY_BY_SLUG = {c.slug: c for c in CITIES}
