"""Select the forecast that would have been available for each target hour."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from zoneinfo import ZoneInfo

import pandas as pd

LONDON = ZoneInfo("Europe/London")
SELECTED_COLUMNS = ["start_time", "forecast_mw", "publish_time", "horizon_h"]


@dataclass(frozen=True)
class ForecastJoin:
    """On-the-hour forecasts matched to actual generation.

    coverage is matched hours divided by 24 hours for each UK delivery day
    present in the actuals passed in.
    """

    frame: pd.DataFrame
    coverage: float


def parse_gate_time(value: str) -> time:
    """Parse a gate time written as HH:MM (24-hour, zero-padded)."""
    parts = value.split(":")
    if len(parts) != 2 or len(parts[0]) != 2 or len(parts[1]) != 2:
        raise ValueError(f"Gate time must be HH:MM, got {value!r}")
    if not (parts[0].isdigit() and parts[1].isdigit()):
        raise ValueError(f"Gate time must be HH:MM, got {value!r}")
    hour, minute = int(parts[0]), int(parts[1])
    if hour > 23 or minute > 59:
        raise ValueError(f"Gate time must be HH:MM, got {value!r}")
    return time(hour, minute)


def delivery_dates(timestamps: pd.Series) -> pd.Series:
    """UK local calendar date for each UTC timestamp."""
    local = timestamps.dt.tz_convert(LONDON)
    return pd.Series(local.dt.date, index=timestamps.index)


def select_at_gate(
    forecasts: pd.DataFrame,
    start_date: date,
    end_date: date,
    gate_time: time,
) -> pd.DataFrame:
    """Latest forecast published at or before the previous day's gate time.

    The gate is Europe/London local time on the day before the delivery day.
    """
    in_range = _in_delivery_range(forecasts, start_date, end_date)
    if in_range.empty:
        return _empty_selected()
    cutoff = _gate_cutoff(in_range["start_time"], gate_time)
    qualified = in_range.loc[in_range["publish_time"] <= cutoff]
    return _as_selected(_latest_publish(qualified))


def select_min_horizon(
    forecasts: pd.DataFrame,
    start_date: date,
    end_date: date,
    min_horizon_h: float,
) -> pd.DataFrame:
    """Latest forecast whose lead time is at least min_horizon_h hours."""
    in_range = _in_delivery_range(forecasts, start_date, end_date)
    if in_range.empty:
        return _empty_selected()
    horizon = _horizon_hours(in_range["start_time"], in_range["publish_time"])
    qualified = in_range.loc[horizon >= min_horizon_h]
    return _as_selected(_latest_publish(qualified))


def actuals_in_range(actuals: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    """Half-hourly actuals whose UK delivery day falls in the inclusive range."""
    if actuals.empty:
        return actuals.loc[:, ["start_time", "generation_mw"]].copy()
    mask = _date_mask(actuals["start_time"], start_date, end_date)
    return actuals.loc[mask, ["start_time", "generation_mw"]].reset_index(drop=True)


def join_with_actuals(selected: pd.DataFrame, actuals: pd.DataFrame) -> ForecastJoin:
    """Inner-join hourly forecasts to the actual at the same start time.

    Half-hour actuals do not match. Coverage uses 24 expected hours per UK
    delivery day found in actuals.
    """
    if selected.empty or actuals.empty:
        return ForecastJoin(frame=_empty_joined(), coverage=0.0)

    on_hour = actuals.loc[
        actuals["start_time"].dt.minute.eq(0) & actuals["start_time"].dt.second.eq(0),
        ["start_time", "generation_mw"],
    ]
    on_hour = on_hour.drop_duplicates(subset=["start_time"], keep="last")
    merged = selected.merge(on_hour, on="start_time", how="inner")
    merged["actual_mw"] = merged["generation_mw"].astype(float)
    merged["error_mw"] = merged["forecast_mw"] - merged["actual_mw"]
    columns = [*SELECTED_COLUMNS, "actual_mw", "error_mw"]
    frame = merged.loc[:, columns].sort_values("start_time").reset_index(drop=True)
    expected = _expected_hours(actuals)
    matched = int(frame["start_time"].nunique())
    coverage = matched / expected if expected else 0.0
    return ForecastJoin(frame=frame, coverage=coverage)


def _in_delivery_range(forecasts: pd.DataFrame, start_date: date, end_date: date) -> pd.DataFrame:
    if forecasts.empty:
        return forecasts.copy()
    mask = _date_mask(forecasts["start_time"], start_date, end_date)
    return forecasts.loc[mask].copy()


def _date_mask(timestamps: pd.Series, start_date: date, end_date: date) -> pd.Series:
    delivery = delivery_dates(timestamps)
    return (delivery >= start_date) & (delivery <= end_date)


def _gate_cutoff(start_times: pd.Series, gate_time: time) -> pd.Series:
    """Previous UK local day at gate_time, expressed in UTC."""
    local = start_times.dt.tz_convert(LONDON)
    previous_midnight = local.dt.normalize() - pd.Timedelta(days=1)
    gate = pd.Timedelta(hours=gate_time.hour, minutes=gate_time.minute, seconds=gate_time.second)
    return (previous_midnight + gate).dt.tz_convert("UTC")


def _horizon_hours(start_times: pd.Series, publish_times: pd.Series) -> pd.Series:
    return (start_times - publish_times).dt.total_seconds() / 3600


def _latest_publish(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame
    ordered = frame.sort_values(["start_time", "publish_time"], kind="mergesort")
    return ordered.groupby("start_time", as_index=False, sort=False).tail(1)


def _as_selected(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return _empty_selected()
    out = pd.DataFrame(
        {
            "start_time": frame["start_time"].to_numpy(),
            "forecast_mw": frame["generation_mw"].astype(float).to_numpy(),
            "publish_time": frame["publish_time"].to_numpy(),
            "horizon_h": _horizon_hours(frame["start_time"], frame["publish_time"]).to_numpy(),
        }
    )
    out["start_time"] = pd.to_datetime(out["start_time"], utc=True)
    out["publish_time"] = pd.to_datetime(out["publish_time"], utc=True)
    return out.sort_values("start_time").reset_index(drop=True)


def _empty_selected() -> pd.DataFrame:
    return pd.DataFrame(columns=SELECTED_COLUMNS)


def _empty_joined() -> pd.DataFrame:
    return pd.DataFrame(columns=[*SELECTED_COLUMNS, "actual_mw", "error_mw"])


def _expected_hours(actuals: pd.DataFrame) -> int:
    if actuals.empty:
        return 0
    return int(delivery_dates(actuals["start_time"]).nunique()) * 24
