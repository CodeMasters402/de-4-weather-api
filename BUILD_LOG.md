# DE-4 Build Log

## 2026-12-08 — Built end to end (live Open-Meteo API)

### Steps
1. Scaffold: layout, pinned requirements, Makefile, git repo (local commits only).
2. Install: `soda-core-duckdb==3.5.3` does not exist (latest 3.5.6) — repinned.
   `dbt-core==1.10.12` unresolvable: it needs `dbt-semantic-interfaces`
   0.9.2–0.9.x, whose releases are missing from the index — moved to the
   1.11 line (`dbt-core==1.11.17`, `dbt-duckdb==1.11.1`).
3. `duckdb==1.4.2` conflicts with Soda (`duckdb<1.1.0`) — pinned
   `duckdb==1.0.0`. dbt-duckdb 1.11 accepts `duckdb>=1.0.0`.
4. Soda CLI crashed on import: `distutils` removed in Python 3.12.
   Fixed with `setuptools==69.5.1` (restores the distutils shim).
5. Loader: DuckDB 1.0 cannot cast `'YYYY-MM-DDTHH:MM'` strings to
   TIMESTAMP via bound parameters — loader converts to `datetime` first.
6. Prefect ephemeral server crashed on start: VM `NO_PROXY` has bracketed
   IPv6 entries (`[::1]`) that httpx cannot parse as URL patterns.
   Flow strips IPv6 entries from NO_PROXY at import; proxy itself untouched.
7. dbt failed: `path: ../data/weather.duckdb` resolved relative to CWD
   (project root), not the dbt project dir. Fixed: `path: data/weather.duckdb`
   + run dbt from project root everywhere (Makefile targets updated).
8. dbt created `main_staging`/`main_marts` schemas (dbt-duckdb prefixes
   custom schemas). Added `generate_schema_name` macro (same as DE-1);
   models now land in `staging` / `marts`.
9. Soda config key is `path:`, not `database:` — scan failed to connect
   until corrected.
10. `mart_city_current` first showed the END of the forecast window.
    Fixed with `utc_offset_seconds` from the API: "current" = latest hour
    at or before now in each city's own timezone.
11. Makefile `dbt-test`/`dbt-docs` targets were lost by a bad sed — re-added.

### Verified results (2026-12-08, live API, three full runs)
- Ingest: 2,160 rows (216/hourly per city x 10 cities), raw table 2,160.
- dbt run: 3/3 models. dbt test: 12/12 passed.
- Soda scan: 29/29 checks passed (4 raw + 9 staging + 10 daily + 6 current).
- pytest: 9 passed (8 unit + 1 end-to-end live-API run).
- Current conditions verified sane: Karachi 22.6 C at 22:00 local,
  Lahore 13.3 C, Islamabad 9.0 C, London 9.1 C, Tokyo 11.0 C.

### Notes
- No GitHub repo created yet (parent handles publishing after approval).
- `data/weather.duckdb` is gitignored (2.1 MB, rebuilt by `make run`).
- Daily schedule is declared in `prefect.yaml` (06:00 UTC) and executed
  by `.github/workflows/daily.yml`; no daemon runs on this VM.
