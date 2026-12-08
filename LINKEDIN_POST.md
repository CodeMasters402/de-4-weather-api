# LinkedIn post draft (DE-4) — DRAFT ONLY, do not post or create a Project entry

Built a daily weather data pipeline end to end: the Open-Meteo API feeds
10 cities — Karachi, Lahore and Islamabad plus Dubai, London, Paris,
New York, Tokyo, Singapore and Sydney — into DuckDB, orchestrated by
Prefect, transformed with dbt, and guarded by 29 Soda data-quality checks
that fail the whole run loudly if the data goes bad. GitHub Actions fires
it every morning at 06:00 UTC.

Every run ingests 2,160 hourly rows, builds a daily summary per city and
a current-conditions mart. The part I'm proudest of: the "current" mart
first showed the end of the forecast window, not the weather right now —
fixed it by using each city's UTC offset so "now" means now in Karachi
and in Sydney at the same time.

Stack: Python, Prefect, dbt, Soda, DuckDB, GitHub Actions. No API key,
no Docker, no servers to babysit.

Repo: CodeMasters402/de-4-weather-api (link on publish)
