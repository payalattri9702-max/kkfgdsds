"""Summarise downloaded wind actuals and forecasts.

Reads backend/data/actuals.csv and backend/data/forecasts.csv and writes
analysis/exploration_report.md. This is exploratory only and is not used by
the application.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ACTUALS_PATH = ROOT / "backend" / "data" / "actuals.csv"
FORECASTS_PATH = ROOT / "backend" / "data" / "forecasts.csv"
REPORT_PATH = ROOT / "analysis" / "exploration_report.md"

HORIZON_BINS = [0, 6, 12, 24, 36, 48, float("inf")]
HORIZON_LABELS = ["0-6", "6-12", "12-24", "24-36", "36-48", "48+"]
DECISION_HOUR = 9
DECISION_MINUTE = 20


def load_actuals(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["start_time"])
    frame["start_time"] = pd.to_datetime(frame["start_time"], utc=True)
    return frame.sort_values("start_time").reset_index(drop=True)


def load_forecasts(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, parse_dates=["publish_time", "start_time"])
    frame["publish_time"] = pd.to_datetime(frame["publish_time"], utc=True)
    frame["start_time"] = pd.to_datetime(frame["start_time"], utc=True)
    return frame.sort_values(["publish_time", "start_time"]).reset_index(drop=True)


def half_hour_gaps(actuals: pd.DataFrame) -> pd.DatetimeIndex:
    """Missing half-hours between the first and last observed actual."""
    if actuals.empty:
        return pd.DatetimeIndex([], tz="UTC")
    expected = pd.date_range(
        actuals["start_time"].min(),
        actuals["start_time"].max(),
        freq="30min",
        tz="UTC",
    )
    present = pd.DatetimeIndex(actuals["start_time"].unique())
    return expected.difference(present)


def unique_publishes(forecasts: pd.DataFrame) -> pd.Series:
    if forecasts.empty:
        return pd.Series(dtype="datetime64[ns, UTC]")
    return pd.Series(forecasts["publish_time"].drop_duplicates().sort_values())


def publish_time_of_day(publishes: pd.Series) -> pd.Series:
    clock = publishes.dt.strftime("%H:%M")
    return clock.value_counts().sort_index()


def latest_publish_before_decision(forecasts: pd.DataFrame) -> pd.Series:
    """Latest publish at or before 09:20 UTC on each day that has a publish."""
    if forecasts.empty:
        return pd.Series(dtype="object")
    publishes = unique_publishes(forecasts)
    first = publishes.iloc[0].date()
    last = publishes.iloc[-1].date()
    chosen: list[pd.Timestamp] = []
    for day in pd.date_range(first, last, freq="D", tz="UTC"):
        deadline = day + pd.Timedelta(hours=DECISION_HOUR, minutes=DECISION_MINUTE)
        available = publishes[publishes <= deadline]
        if available.empty:
            continue
        chosen.append(available.iloc[-1])
    return pd.Series(chosen, dtype="datetime64[ns, UTC]")


def accuracy_by_horizon(actuals: pd.DataFrame, forecasts: pd.DataFrame) -> pd.DataFrame:
    """Error of on-the-hour forecasts against the actual at the same start time."""
    on_hour = actuals.loc[actuals["start_time"].dt.minute == 0, ["start_time", "generation_mw"]]
    joined = forecasts.merge(on_hour, on="start_time", suffixes=("_forecast", "_actual"))
    if joined.empty:
        return pd.DataFrame(
            columns=["horizon", "count", "mae", "bias", "rmse", "p90_abs_error"]
        )
    joined["horizon_hours"] = (
        joined["start_time"] - joined["publish_time"]
    ).dt.total_seconds() / 3600
    joined = joined.loc[joined["horizon_hours"] > 0]
    joined["error"] = joined["generation_mw_forecast"] - joined["generation_mw_actual"]
    joined["horizon"] = pd.cut(
        joined["horizon_hours"],
        bins=HORIZON_BINS,
        labels=HORIZON_LABELS,
        right=False,
    )
    rows: list[dict[str, object]] = []
    for label in HORIZON_LABELS:
        bucket = joined.loc[joined["horizon"] == label, "error"]
        if bucket.empty:
            rows.append(
                {
                    "horizon": label,
                    "count": 0,
                    "mae": None,
                    "bias": None,
                    "rmse": None,
                    "p90_abs_error": None,
                }
            )
            continue
        rows.append(
            {
                "horizon": label,
                "count": int(len(bucket)),
                "mae": float(bucket.abs().mean()),
                "bias": float(bucket.mean()),
                "rmse": float((bucket.pow(2).mean()) ** 0.5),
                "p90_abs_error": float(bucket.abs().quantile(0.9)),
            }
        )
    return pd.DataFrame(rows)


def _fmt(value: float | None, digits: int = 1) -> str:
    if value is None or pd.isna(value):
        return "—"
    return f"{value:,.{digits}f}"


def _markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    head = "| " + " | ".join(headers) + " |"
    rule = "| " + " | ".join("---" for _ in headers) + " |"
    body = ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join([head, rule, *body])


def build_report(actuals: pd.DataFrame, forecasts: pd.DataFrame) -> str:
    gaps = half_hour_gaps(actuals)
    span_start = actuals["start_time"].min()
    span_end = actuals["start_time"].max()
    expected = 0
    if len(actuals):
        expected = len(pd.date_range(span_start, span_end, freq="30min", tz="UTC"))
    publishes = unique_publishes(forecasts)
    publishes_per_day = (
        publishes.dt.floor("D").value_counts().sort_index()
        if len(publishes)
        else pd.Series(dtype="int64")
    )
    clock_counts = publish_time_of_day(publishes) if len(publishes) else pd.Series(dtype="int64")
    horizon_hours = (
        (forecasts["start_time"] - forecasts["publish_time"]).dt.total_seconds() / 3600
        if len(forecasts)
        else pd.Series(dtype="float64")
    )
    decision = latest_publish_before_decision(forecasts)
    decision_clock = (
        decision.dt.strftime("%H:%M").value_counts().sort_index()
        if len(decision)
        else pd.Series(dtype="int64")
    )
    accuracy = accuracy_by_horizon(actuals, forecasts)

    if len(gaps) == 0:
        gap_lines = "None."
    else:
        gap_lines = "\n".join(f"- {stamp.strftime('%Y-%m-%dT%H:%M:%SZ')}" for stamp in gaps)
    day_rows = [
        [stamp.strftime("%Y-%m-%d"), str(int(count))] for stamp, count in publishes_per_day.items()
    ]
    clock_rows = [[clock, str(int(count))] for clock, count in clock_counts.items()]
    decision_rows = [[clock, str(int(count))] for clock, count in decision_clock.items()]
    accuracy_rows = [
        [
            str(row.horizon),
            str(int(row.count)),
            _fmt(row.mae),
            _fmt(row.bias),
            _fmt(row.rmse),
            _fmt(row.p90_abs_error),
        ]
        for row in accuracy.itertuples(index=False)
    ]

    sections = [
        "# Wind data exploration",
        "",
        "## Actuals",
        "",
        f"- Rows: {len(actuals)}",
        "- Range: "
        f"{span_start.strftime('%Y-%m-%dT%H:%M:%SZ')} to "
        f"{span_end.strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Expected half-hours in that range: {expected}",
        f"- Present half-hours: {actuals['start_time'].nunique()}",
        f"- Missing half-hours: {len(gaps)}",
        "",
        gap_lines,
        "",
        f"- Generation MW: min {_fmt(actuals['generation_mw'].min())}, "
        f"mean {_fmt(actuals['generation_mw'].mean())}, "
        f"max {_fmt(actuals['generation_mw'].max())}",
        "",
        "## Forecasts",
        "",
        f"- Rows: {len(forecasts)}",
        f"- Publish range: {forecasts['publish_time'].min().strftime('%Y-%m-%dT%H:%M:%SZ')} "
        f"to {forecasts['publish_time'].max().strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Target start range: {forecasts['start_time'].min().strftime('%Y-%m-%dT%H:%M:%SZ')} "
        f"to {forecasts['start_time'].max().strftime('%Y-%m-%dT%H:%M:%SZ')}",
        f"- Horizon hours: min {_fmt(horizon_hours.min(), 2)}, "
        f"median {_fmt(horizon_hours.median(), 2)}, "
        f"max {_fmt(horizon_hours.max(), 2)}",
        "",
        "### Publishes per day",
        "",
        _markdown_table(["date", "publishes"], day_rows),
        "",
        "### Publish time of day (UTC)",
        "",
        _markdown_table(["time", "count"], clock_rows),
        "",
        "## On-the-hour forecast error by horizon",
        "",
        "Each forecast is joined to the actual at the same start time. "
        "Error is forecast minus actual, in MW. Horizon buckets are left-closed.",
        "",
        _markdown_table(
            ["horizon_hours", "count", "mae", "bias", "rmse", "p90_abs_error"],
            accuracy_rows,
        ),
        "",
        "## Latest publish available at 09:20 UTC",
        "",
        f"For each day from {decision.iloc[0].strftime('%Y-%m-%d')} "
        f"to {decision.iloc[-1].strftime('%Y-%m-%d')}, the newest publish at or before "
        "09:20 UTC. The table is the time-of-day of that publish.",
        "",
        _markdown_table(["publish_time_utc", "days"], decision_rows),
        "",
    ]
    return "\n".join(sections)


def main() -> None:
    actuals = load_actuals(ACTUALS_PATH)
    forecasts = load_forecasts(FORECASTS_PATH)
    report = build_report(actuals, forecasts)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report, end="")


if __name__ == "__main__":
    main()
