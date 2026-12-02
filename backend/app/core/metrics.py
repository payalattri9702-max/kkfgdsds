"""Error summaries for a joined forecast and actual series."""

from __future__ import annotations

import math
from datetime import date

import pandas as pd

from app.core.selection import LONDON, delivery_dates

HORIZON_BINS = [0, 6, 12, 24, 36, 48, math.inf]
HORIZON_LABELS = ["0-6", "6-12", "12-24", "24-36", "36-48", "48+"]

SUMMARY_KEYS = (
    "count",
    "mae",
    "rmse",
    "bias",
    "p50_abs",
    "p90_abs",
    "p95_abs",
    "max_abs",
    "p10_err",
    "p90_err",
    "mean_actual",
    "nmae_pct",
)


def summary(joined: pd.DataFrame) -> dict[str, float | int | None]:
    """Aggregate error statistics. MW values are rounded to 1 decimal.

    error_mw is forecast minus actual. Empty input returns count 0 and None
    for every metric.
    """
    if joined.empty:
        return {key: (0 if key == "count" else None) for key in SUMMARY_KEYS}
    error = joined["error_mw"].astype(float)
    actual = joined["actual_mw"].astype(float)
    absolute = error.abs()
    mae = float(absolute.mean())
    mean_actual = float(actual.mean())
    nmae = None if mean_actual == 0 else mae / mean_actual * 100
    return {
        "count": int(len(joined)),
        "mae": _mw(mae),
        "rmse": _mw(float((error.pow(2).mean()) ** 0.5)),
        "bias": _mw(float(error.mean())),
        "p50_abs": _mw(float(absolute.quantile(0.5))),
        "p90_abs": _mw(float(absolute.quantile(0.9))),
        "p95_abs": _mw(float(absolute.quantile(0.95))),
        "max_abs": _mw(float(absolute.max())),
        "p10_err": _mw(float(error.quantile(0.1))),
        "p90_err": _mw(float(error.quantile(0.9))),
        "mean_actual": _mw(mean_actual),
        "nmae_pct": _mw(nmae),
    }


def error_by_horizon(
    forecasts: pd.DataFrame,
    actuals: pd.DataFrame,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    """Error of every forecast row, grouped by lead-time bucket.

    Buckets are left-closed: 6.0 hours belongs in "6-12", 12.0 in "12-24".
    """
    rows = _all_joined(forecasts, actuals, start_date, end_date)
    records: list[dict[str, float | int | str | None]] = []
    if rows.empty:
        grouped = {label: rows for label in HORIZON_LABELS}
    else:
        rows = rows.copy()
        rows["bucket"] = pd.cut(
            rows["horizon_h"],
            bins=HORIZON_BINS,
            labels=HORIZON_LABELS,
            right=False,
        )
        grouped = {label: rows.loc[rows["bucket"] == label] for label in HORIZON_LABELS}
    for label in HORIZON_LABELS:
        part = grouped[label]
        stats = _level_stats(part["error_mw"] if not part.empty else part)
        records.append({"horizon": label, **stats})
    return pd.DataFrame(records)


def error_by_hour_of_day(joined: pd.DataFrame) -> pd.DataFrame:
    """Count, MAE, and bias for each UK local hour from 0 to 23."""
    hours = pd.Series(dtype="int64")
    errors = pd.Series(dtype="float64")
    if not joined.empty:
        hours = joined["start_time"].dt.tz_convert(LONDON).dt.hour
        errors = joined["error_mw"].astype(float)
    records: list[dict[str, float | int | None]] = []
    for hour in range(24):
        if joined.empty:
            part = errors
        else:
            part = errors.loc[hours == hour]
        stats = _level_stats(part)
        records.append(
            {"hour": hour, "count": stats["count"], "mae": stats["mae"], "bias": stats["bias"]}
        )
    return pd.DataFrame(records)


def daily_error(joined: pd.DataFrame) -> pd.DataFrame:
    """MAE, bias, and maximum absolute error for each UK delivery day."""
    if joined.empty:
        return pd.DataFrame(columns=["delivery_day", "mae", "bias", "max_abs"])
    frame = joined.copy()
    frame["delivery_day"] = delivery_dates(frame["start_time"])
    records: list[dict[str, object]] = []
    for day, part in frame.groupby("delivery_day", sort=True):
        error = part["error_mw"].astype(float)
        records.append(
            {
                "delivery_day": day,
                "mae": _mw(float(error.abs().mean())),
                "bias": _mw(float(error.mean())),
                "max_abs": _mw(float(error.abs().max())),
            }
        )
    return pd.DataFrame(records)


def error_histogram(
    joined: pd.DataFrame, bin_width_mw: float = 500
) -> list[dict[str, float | int]]:
    """Count forecast errors in fixed-width bins. Counts sum to the row count."""
    if joined.empty:
        return []
    errors = joined["error_mw"].astype(float)
    width = float(bin_width_mw)
    minimum = float(errors.min())
    maximum = float(errors.max())
    start = math.floor(minimum / width) * width
    end = math.ceil(maximum / width) * width
    if end <= start:
        end = start + width
    edges = [start]
    while edges[-1] < end - 1e-9:
        edges.append(edges[-1] + width)
    if maximum >= edges[-1]:
        edges.append(edges[-1] + width)
    categories = pd.cut(errors, bins=edges, right=False)
    counts = categories.value_counts(sort=False)
    bins: list[dict[str, float | int]] = []
    for interval, count in counts.items():
        bins.append(
            {
                "bin_start": _mw(float(interval.left)),
                "bin_end": _mw(float(interval.right)),
                "count": int(count),
            }
        )
    return bins


def cover_recommendation(joined: pd.DataFrame, quantile: float = 0.9) -> dict[str, float | None]:
    """Asymmetric cover around a biased forecast error, in MW rounded to 10.

    shortfall_risk_mw is how far generation can fall below the forecast while
    still covering the requested share of hours. surplus_risk_mw is the same
    distance above the forecast. Both are floored at zero.
    """
    empty = {
        "shortfall_risk_mw": None,
        "surplus_risk_mw": None,
        "bias_mw": None,
        "p90_abs_mw": None,
        "quantile": quantile,
    }
    if joined.empty:
        return empty
    error = joined["error_mw"].astype(float)
    shortfall = max(0.0, float(error.quantile(quantile)))
    surplus = max(0.0, -float(error.quantile(1 - quantile)))
    return {
        "shortfall_risk_mw": _nearest_10(shortfall),
        "surplus_risk_mw": _nearest_10(surplus),
        "bias_mw": _nearest_10(float(error.mean())),
        "p90_abs_mw": _nearest_10(float(error.abs().quantile(0.9))),
        "quantile": quantile,
    }


def _all_joined(
    forecasts: pd.DataFrame,
    actuals: pd.DataFrame,
    start_date: date,
    end_date: date,
) -> pd.DataFrame:
    if forecasts.empty or actuals.empty:
        return pd.DataFrame(columns=["error_mw", "horizon_h"])
    delivery = delivery_dates(forecasts["start_time"])
    in_range = forecasts.loc[(delivery >= start_date) & (delivery <= end_date)]
    on_hour = actuals.loc[
        actuals["start_time"].dt.minute.eq(0) & actuals["start_time"].dt.second.eq(0),
        ["start_time", "generation_mw"],
    ].drop_duplicates("start_time")
    merged = in_range.merge(on_hour, on="start_time", how="inner")
    if merged.empty:
        return pd.DataFrame(columns=["error_mw", "horizon_h"])
    horizon = (merged["start_time"] - merged["publish_time"]).dt.total_seconds() / 3600
    error = merged["generation_mw_x"].astype(float) - merged["generation_mw_y"].astype(float)
    return pd.DataFrame({"error_mw": error.to_numpy(), "horizon_h": horizon.to_numpy()})


def _level_stats(error: pd.Series) -> dict[str, float | int | None]:
    if error.empty:
        return {"count": 0, "mae": None, "bias": None, "p90_abs": None}
    values = error.astype(float)
    return {
        "count": int(len(values)),
        "mae": _mw(float(values.abs().mean())),
        "bias": _mw(float(values.mean())),
        "p90_abs": _mw(float(values.abs().quantile(0.9))),
    }


def _nearest_10(value: float) -> float:
    return float(math.floor(value / 10 + 0.5) * 10)


def _mw(value: float | None) -> float | None:
    if value is None or pd.isna(value):
        return None
    return round(float(value), 1)
