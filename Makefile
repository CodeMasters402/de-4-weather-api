# DE-4 — Weather API Ingestion Pipeline (local, no Docker)
VENV := venv/bin
PY := $(VENV)/python

.PHONY: help setup run dbt-run soda-scan test clean

help:
	@echo "make setup     — create venv + install pinned deps"
	@echo "make run       — run the full Prefect pipeline (ingest -> dbt -> Soda)"
	@echo "make dbt-run   — dbt run (build all models)"
	@echo "make soda-scan — Soda scan (data-quality checks on the marts)"
	@echo "make test      — pytest suite"

setup:
	python3 -m venv venv
	$(VENV)/pip install --upgrade pip
	$(VENV)/pip install -r requirements.txt

run:
	$(PY) flows/weather_pipeline.py

dbt-run:
	$(VENV)/dbt run --profiles-dir dbt --project-dir dbt

dbt-test:
	$(VENV)/dbt test --profiles-dir dbt --project-dir dbt

dbt-docs:
	$(VENV)/dbt docs generate --profiles-dir dbt --project-dir dbt

soda-scan:
	cd soda && ../$(VENV)/soda scan -d weather_duckdb -c configuration.yml checks.yml

test:
	$(VENV)/pytest -q
