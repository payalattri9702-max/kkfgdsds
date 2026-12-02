"""Load stored data, select a forecast, and shape API payloads."""

from __future__ import annotations

from datetime import date

import pandas as pd

from app.api.deps import ResolvedQuery
from app.core.metrics import (
    cover_recommendation,
    daily_error,
    error_by_horizon,
    error_by_hour_of_day,
    error_histogram,
    summary,
)
from app.core.selection import (
    actuals_in_range,
    delivery_dates,
    join_with_actuals,
    parse_gate_time,
    select_at_gate,
    select_min_horizon,
)
from app.data.loader import load_actuals, load_forecasts, load_metadata
from app.models import (
    ActualPoint,
    CoverMetrics,
    DailyMetric,
    DataProvenance,
    DateRange,
    ForecastPoint,
    GatePreset,
    HistogramBin,
    HorizonBucket,
    HorizonLimits,
    HourMetric,
    MetaResponse,
    MetricsResponse,
    PublishUse,
    QueryDefaults,
    ResolvedParams,
    SeriesResponse,
    SummaryMetrics,
)

GATE_PRESETS = (
    GatePreset(label="EPEX 60-min auction", time="09:20"),
    GatePreset(label="N2EX day-ahead auction", time="09:50"),
)


def available_delivery_days() -> tuple[date, date]:
    """First and last UK delivery day present in the actuals file."""
    actuals = load_actuals()
    if actuals.empty:
        raise ValueError("actuals.csv has no rows")
    days = delivery_dates(actuals["start_time"])
    return min(days), max(days)


def build_meta() -> MetaResponse:
    """Describe the dataset, presets, and default query."""
    start, end = available_delivery_days()
    metadata = load_metadata()
    sources = metadata.get("sources")
    if not isinstance(sources, dict):
        raise ValueError("metadata.json is missing source URLs")
    return MetaResponse(
        available=DateRange(start_date=start, end_date=end),
        gate_presets=list(GATE_PRESETS),
        defaults=QueryDefaults(mode="gate", gate="09:20", horizon_h=24),
        horizon_limits=HorizonLimits(min=0, max=72),
        data=DataProvenance(
            fetched_at=str(metadata["fetched_at"]),
            actual_rows=int(metadata["actuals"]["row_count"]),
            forecast_rows=int(metadata["forecasts"]["row_count"]),
            source_urls={str(key): str(value) for key, value in sources.items()},
        ),
    )


def build_series(params: ResolvedQuery) -> SeriesResponse:
    """Return the selected hourly forecast and the half-hourly actuals."""
    selected, ranged, joined = _select(params)
    frame = joined.frame
    publishes = (
        frame.groupby("publish_time", sort=True)
        .size()
        .rename("hours")
        .reset_index()
        if not frame.empty
        else pd.DataFrame(columns=["publish_time", "hours"])
    )
    return SeriesResponse(
        params=_params(params),
        coverage=joined.coverage,
        forecasts=[
            ForecastPoint(
                time=_z(row.start_time),
                forecast_mw=_mw(row.forecast_mw),
                published_at=_z(row.publish_time),
                horizon_h=_mw(row.horizon_h),
                actual_mw=_mw(row.actual_mw),
                error_mw=_mw(row.error_mw),
            )
            for row in frame.itertuples(index=False)
        ],
        actuals=[
            ActualPoint(time=_z(row.start_time), actual_mw=_mw(row.generation_mw))
            for row in ranged.itertuples(index=False)
        ],
        publishes_used=[
            PublishUse(published_at=_z(row.publish_time), hours=int(row.hours))
            for row in publishes.itertuples(index=False)
        ],
    )


def build_metrics(params: ResolvedQuery) -> MetricsResponse:
    """Return accuracy summaries for the selected forecast."""
    _, _, joined = _select(params)
    frame = joined.frame
    return MetricsResponse(
        params=_params(params),
        coverage=joined.coverage,
        summary=SummaryMetrics.model_validate(summary(frame)),
        cover=CoverMetrics.model_validate(cover_recommendation(frame)),
        by_hour=[
            HourMetric.model_validate(row)
            for row in error_by_hour_of_day(frame).to_dict("records")
        ],
        daily=[
            DailyMetric(
                date=row.delivery_day,
                mae=row.mae,
                bias=row.bias,
                max_abs=row.max_abs,
            )
            for row in daily_error(frame).itertuples(index=False)
        ],
        histogram=[HistogramBin.model_validate(item) for item in error_histogram(frame)],
    )


def build_error_by_horizon(start: date, end: date) -> list[HorizonBucket]:
    """Return lead-time error buckets for every stored forecast in the window."""
    table = error_by_horizon(load_forecasts(), load_actuals(), start, end)
    return [HorizonBucket.model_validate(row) for row in table.to_dict("records")]


def _select(params: ResolvedQuery):
    actuals = load_actuals()
    forecasts = load_forecasts()
    if params.mode == "horizon":
        selected = select_min_horizon(forecasts, params.start, params.end, params.horizon_h)
    else:
        selected = select_at_gate(forecasts, params.start, params.end, parse_gate_time(params.gate))
    ranged = actuals_in_range(actuals, params.start, params.end)
    return selected, ranged, join_with_actuals(selected, ranged)


def _params(params: ResolvedQuery) -> ResolvedParams:
    return ResolvedParams(
        start=params.start,
        end=params.end,
        mode=params.mode,
        gate=params.gate,
        horizon_h=params.horizon_h,
    )


def _z(value: pd.Timestamp) -> str:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    return stamp.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")


def _mw(value: float) -> float:
    return round(float(value), 1)
