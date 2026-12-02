"""Forecast selection rules, using tiny hand-built frames."""

from datetime import date

import pandas as pd
import pytest
from app.core.selection import (
    actuals_in_range,
    join_with_actuals,
    parse_gate_time,
    select_at_gate,
    select_min_horizon,
)

DAY = date(2026, 1, 3)
GATE = parse_gate_time("09:20")


def _forecasts(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "publish_time": pd.to_datetime([row[0] for row in rows], utc=True),
            "start_time": pd.to_datetime([row[1] for row in rows], utc=True),
            "generation_mw": [row[2] for row in rows],
        }
    )


def _actuals(rows: list[tuple[str, float]]) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "start_time": pd.to_datetime([row[0] for row in rows], utc=True),
            "generation_mw": [row[1] for row in rows],
        }
    )


def test_cutoff_is_inclusive_and_one_minute_late_is_excluded() -> None:
    forecasts = _forecasts(
        [
            ("2026-01-02T09:20:00Z", "2026-01-03T12:00:00Z", 100),
            ("2026-01-02T09:21:00Z", "2026-01-03T13:00:00Z", 200),
        ]
    )
    selected = select_at_gate(forecasts, DAY, DAY, GATE)
    assert list(selected["start_time"].dt.strftime("%H:%M")) == ["12:00"]
    assert selected.iloc[0]["forecast_mw"] == 100


def test_latest_qualifying_publish_wins() -> None:
    forecasts = _forecasts(
        [
            ("2026-01-02T02:30:00Z", "2026-01-03T12:00:00Z", 10),
            ("2026-01-02T07:30:00Z", "2026-01-03T12:00:00Z", 40),
            ("2026-01-02T09:21:00Z", "2026-01-03T12:00:00Z", 999),
        ]
    )
    selected = select_at_gate(forecasts, DAY, DAY, GATE)
    assert len(selected) == 1
    assert selected.iloc[0]["forecast_mw"] == 40
    assert selected.iloc[0]["publish_time"] == pd.Timestamp("2026-01-02T07:30:00Z")


def test_missing_hour_is_absent_and_coverage_uses_24_hours() -> None:
    forecasts = _forecasts([("2026-01-02T07:30:00Z", "2026-01-03T12:00:00Z", 50)])
    actuals = _actuals(
        [
            ("2026-01-03T12:00:00Z", 40),
            ("2026-01-03T13:00:00Z", 45),
            ("2026-01-03T12:30:00Z", 41),
        ]
    )
    selected = select_at_gate(forecasts, DAY, DAY, GATE)
    assert list(selected["start_time"].dt.hour) == [12]
    joined = join_with_actuals(selected, actuals_in_range(actuals, DAY, DAY))
    assert len(joined.frame) == 1
    assert joined.frame.iloc[0]["actual_mw"] == 40
    assert joined.frame.iloc[0]["error_mw"] == 10
    assert joined.coverage == pytest.approx(1 / 24)


def test_bst_delivery_day_and_cutoff() -> None:
    # 2026-07-15 23:00Z is 00:00 BST on 16 July. Gate is 15 July 09:20 BST = 08:20Z.
    forecasts = _forecasts(
        [
            ("2026-07-15T08:20:00Z", "2026-07-15T23:00:00Z", 70),
            ("2026-07-15T08:21:00Z", "2026-07-15T23:00:00Z", 80),
        ]
    )
    delivery = date(2026, 7, 16)
    selected = select_at_gate(forecasts, delivery, delivery, GATE)
    assert len(selected) == 1
    assert selected.iloc[0]["forecast_mw"] == 70
    assert selected.iloc[0]["publish_time"] == pd.Timestamp("2026-07-15T08:20:00Z")
    previous_day = select_at_gate(forecasts, date(2026, 7, 15), date(2026, 7, 15), GATE)
    assert previous_day.empty


def test_min_horizon_boundary_is_inclusive() -> None:
    forecasts = _forecasts(
        [
            ("2026-01-02T12:00:00Z", "2026-01-03T12:00:00Z", 5),
            ("2026-01-02T13:01:00Z", "2026-01-03T13:00:00Z", 6),
        ]
    )
    selected = select_min_horizon(forecasts, DAY, DAY, 24)
    assert list(selected["start_time"].dt.strftime("%H:%M")) == ["12:00"]
    assert selected.iloc[0]["horizon_h"] == pytest.approx(24)


def test_date_range_is_inclusive() -> None:
    forecasts = _forecasts(
        [
            ("2026-01-01T07:00:00Z", "2026-01-02T00:00:00Z", 1),
            ("2026-01-02T07:00:00Z", "2026-01-03T00:00:00Z", 2),
            ("2026-01-03T07:00:00Z", "2026-01-04T00:00:00Z", 3),
        ]
    )
    only_start = select_at_gate(forecasts, date(2026, 1, 2), date(2026, 1, 2), GATE)
    only_end = select_at_gate(forecasts, date(2026, 1, 4), date(2026, 1, 4), GATE)
    middle = select_at_gate(forecasts, date(2026, 1, 3), date(2026, 1, 3), GATE)
    both = select_at_gate(forecasts, date(2026, 1, 2), date(2026, 1, 4), GATE)
    assert list(only_start["forecast_mw"]) == [1]
    assert list(only_end["forecast_mw"]) == [3]
    assert list(middle["forecast_mw"]) == [2]
    assert list(both["forecast_mw"]) == [1, 2, 3]


@pytest.mark.parametrize("value", ["9.20", "25:00", ""])
def test_parse_gate_time_rejects_invalid_values(value: str) -> None:
    with pytest.raises(ValueError):
        parse_gate_time(value)
