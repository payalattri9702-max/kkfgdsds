"""Print core selection and metric summaries for the downloaded dataset."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.metrics import cover_recommendation, error_by_horizon, summary  # noqa: E402
from app.core.selection import (  # noqa: E402
    actuals_in_range,
    join_with_actuals,
    parse_gate_time,
    select_at_gate,
    select_min_horizon,
)
from app.data.loader import load_actuals, load_forecasts  # noqa: E402


def _print_case(title: str, selected, actuals) -> None:
    joined = join_with_actuals(selected, actuals)
    print(title)
    print(f"  selected_hours: {len(selected)}")
    print(f"  coverage: {joined.coverage:.4f}")
    print(f"  summary: {summary(joined.frame)}")
    print(f"  cover_recommendation: {cover_recommendation(joined.frame)}")
    print()


def main() -> None:
    actuals = load_actuals()
    forecasts = load_forecasts()
    local = actuals["start_time"].dt.tz_convert("Europe/London")
    start = local.min().date()
    end = local.max().date()
    ranged_actuals = actuals_in_range(actuals, start, end)
    print(f"delivery days: {start.isoformat()} to {end.isoformat()}")
    print()
    _print_case(
        "gate 09:20",
        select_at_gate(forecasts, start, end, parse_gate_time("09:20")),
        ranged_actuals,
    )
    _print_case(
        "gate 09:50",
        select_at_gate(forecasts, start, end, parse_gate_time("09:50")),
        ranged_actuals,
    )
    _print_case(
        "min horizon 24h",
        select_min_horizon(forecasts, start, end, 24),
        ranged_actuals,
    )
    print("error_by_horizon")
    print(error_by_horizon(forecasts, actuals, start, end).to_string(index=False))


if __name__ == "__main__":
    main()
