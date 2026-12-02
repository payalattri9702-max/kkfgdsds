"""Hand-checked error metrics."""

from datetime import date

import pandas as pd
from app.core.metrics import (
    cover_recommendation,
    error_by_horizon,
    error_histogram,
    summary,
)


def _joined(errors: list[float], actuals: list[float]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "start_time": pd.to_datetime(
                [f"2026-01-03T{hour:02d}:00:00Z" for hour in range(len(errors))],
                utc=True,
            ),
            "forecast_mw": [actual + error for actual, error in zip(actuals, errors, strict=True)],
            "publish_time": pd.to_datetime("2026-01-02T07:30:00Z", utc=True),
            "horizon_h": 12.0,
            "actual_mw": actuals,
            "error_mw": errors,
        }
    )


def test_summary_matches_hand_calculation() -> None:
    # errors 10, -20, 10, 30 against actuals 100, 200, 150, 50
    # MAE 17.5, bias 7.5, RMSE sqrt(375) ≈ 19.365, abs P50 15, P90 27, P95 28.5
    joined = _joined([10, -20, 10, 30], [100, 200, 150, 50])
    stats = summary(joined)
    assert stats["count"] == 4
    assert stats["mae"] == 17.5
    assert stats["bias"] == 7.5
    assert stats["rmse"] == 19.4
    assert stats["p50_abs"] == 15.0
    assert stats["p90_abs"] == 27.0
    assert stats["p95_abs"] == 28.5
    assert stats["max_abs"] == 30.0
    assert stats["p10_err"] == -11.0
    assert stats["p90_err"] == 24.0
    assert stats["mean_actual"] == 125.0
    assert stats["nmae_pct"] == 14.0


def test_empty_summary_returns_none_metrics() -> None:
    stats = summary(joined=_joined([], []))
    assert stats["count"] == 0
    assert all(stats[key] is None for key in stats if key != "count")
    assert all(value is None or value == 0 for value in stats.values())
    assert not any(value != value for value in stats.values() if isinstance(value, float))


def test_horizon_boundaries_fall_in_the_upper_bucket() -> None:
    start = pd.to_datetime(
        ["2026-01-03T00:00:00Z", "2026-01-03T01:00:00Z", "2026-01-03T02:00:00Z"],
        utc=True,
    )
    horizon_hours = [5.9, 6.0, 12.0]
    publish = start - pd.to_timedelta(horizon_hours, unit="h")
    forecasts = pd.DataFrame(
        {
            "publish_time": publish,
            "start_time": start,
            "generation_mw": [10.0, 20.0, 30.0],
        }
    )
    actuals = pd.DataFrame({"start_time": start, "generation_mw": [0.0, 0.0, 0.0]})
    table = error_by_horizon(forecasts, actuals, date(2026, 1, 3), date(2026, 1, 3))
    counts = dict(zip(table["horizon"], table["count"], strict=True))
    assert counts["0-6"] == 1
    assert counts["6-12"] == 1
    assert counts["12-24"] == 1
    assert counts["48+"] == 0


def test_histogram_counts_sum_to_the_row_count() -> None:
    joined = _joined([-100, 0, 499, 500], [100, 100, 100, 100])
    bins = error_histogram(joined, bin_width_mw=500)
    assert sum(item["count"] for item in bins) == len(joined)
    assert bins[0]["bin_start"] == -500
    cover = cover_recommendation(joined)
    assert cover["shortfall_risk_mw"] is not None
    assert cover["quantile"] == 0.9


def test_cover_recommendation_on_skewed_errors() -> None:
    # Sorted errors: -500, -100, 0, 100, 2000.
    # P10 = -340, P90 = 1240, mean = 300, abs P90 = 1400.
    joined = _joined([-500, -100, 0, 100, 2000], [1000, 1000, 1000, 1000, 1000])
    cover = cover_recommendation(joined)
    assert cover == {
        "shortfall_risk_mw": 1240.0,
        "surplus_risk_mw": 340.0,
        "bias_mw": 300.0,
        "p90_abs_mw": 1400.0,
        "quantile": 0.9,
    }
