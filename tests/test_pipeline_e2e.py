"""End-to-end test: runs the real pipeline against the live Open-Meteo API.

This test writes to the project's real data/weather.duckdb (the flow's dbt
step always targets that file). The load is idempotent, so running it twice
is safe. It is slow (~1-2 min: API + dbt + Soda) by design.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "flows"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from de4 import load as db  # noqa: E402
from weather_pipeline import weather_pipeline  # noqa: E402


def test_full_pipeline_end_to_end():
    result = weather_pipeline()
    assert result["inserted"] == 10 * 216, (
        f"expected 2160 rows (10 cities x 216 hours), got {result['inserted']}")
    assert result["total_raw"] >= 2160
    assert result["marts"]["mart_daily_city_summary"] == 90, (
        f"expected 90 daily rows (10 cities x 9 days), got "
        f"{result['marts']['mart_daily_city_summary']}")
    assert result["marts"]["mart_city_current"] == 10
    assert result["marts"]["stg_weather_hourly"] >= 2160
    assert len(result["sample_daily_summary"]) == 5
    # Soda passing is proven by the flow not raising; a failed check raises
    # RuntimeError inside the flow before this point.
