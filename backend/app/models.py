"""Pydantic response models for the forecast API."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["gate", "horizon"]


@dataclass(frozen=True)
class ResolvedQuery:
    """Selection parameters after defaults are filled from the dataset."""

    start: date
    end: date
    mode: Mode
    gate: str
    horizon_h: float


class HealthResponse(BaseModel):
    """Liveness payload."""

    status: Literal["ok"]


class DateRange(BaseModel):
    """Inclusive UK delivery-day range covered by the stored actuals."""

    start_date: date
    end_date: date


class GatePreset(BaseModel):
    """A named UK day-ahead auction gate."""

    label: str
    time: str


class QueryDefaults(BaseModel):
    """Default selection when the client omits query parameters."""

    mode: Mode
    gate: str
    horizon_h: float


class HorizonLimits(BaseModel):
    """Accepted range for the minimum-horizon mode, in hours."""

    min: float
    max: float


class DataProvenance(BaseModel):
    """Download metadata stored beside the CSVs."""

    fetched_at: str
    actual_rows: int
    forecast_rows: int
    source_urls: dict[str, str]


class MetaResponse(BaseModel):
    """Dataset bounds, gate presets, and download provenance."""

    available: DateRange
    gate_presets: list[GatePreset]
    defaults: QueryDefaults
    horizon_limits: HorizonLimits
    data: DataProvenance


class ResolvedParams(BaseModel):
    """Query parameters after defaults and validation."""

    start: date
    end: date
    mode: Mode
    gate: str
    horizon_h: float


class ForecastPoint(BaseModel):
    """One selected hourly forecast joined to the actual generation."""

    time: str
    forecast_mw: float
    published_at: str
    horizon_h: float
    actual_mw: float
    error_mw: float


class ActualPoint(BaseModel):
    """One half-hourly actual generation value."""

    time: str
    actual_mw: float


class PublishUse(BaseModel):
    """How many selected target hours came from one forecast publish."""

    published_at: str
    hours: int


class SeriesResponse(BaseModel):
    """Selected forecasts and the half-hourly actuals behind the chart."""

    params: ResolvedParams
    coverage: float = Field(ge=0, le=1)
    forecasts: list[ForecastPoint]
    actuals: list[ActualPoint]
    publishes_used: list[PublishUse]


class SummaryMetrics(BaseModel):
    """Aggregate error statistics. MW values are rounded to 1 decimal."""

    count: int
    mae: float | None
    rmse: float | None
    bias: float | None
    p50_abs: float | None
    p90_abs: float | None
    p95_abs: float | None
    max_abs: float | None
    p10_err: float | None
    p90_err: float | None
    mean_actual: float | None
    nmae_pct: float | None


class CoverMetrics(BaseModel):
    """Asymmetric MW headroom implied by the signed forecast error."""

    shortfall_risk_mw: float | None
    surplus_risk_mw: float | None
    bias_mw: float | None
    p90_abs_mw: float | None
    quantile: float


class HourMetric(BaseModel):
    """Error for one UK local hour of the day."""

    hour: int = Field(ge=0, le=23)
    count: int
    mae: float | None
    bias: float | None


class DailyMetric(BaseModel):
    """Error for one UK delivery day."""

    date: date
    mae: float | None
    bias: float | None
    max_abs: float | None


class HistogramBin(BaseModel):
    """One bin of the signed error histogram."""

    bin_start: float
    bin_end: float
    count: int


class MetricsResponse(BaseModel):
    """Accuracy summary for the selected forecast."""

    params: ResolvedParams
    coverage: float = Field(ge=0, le=1)
    summary: SummaryMetrics
    cover: CoverMetrics
    by_hour: list[HourMetric]
    daily: list[DailyMetric]
    histogram: list[HistogramBin]


class HorizonBucket(BaseModel):
    """Error across every stored forecast in one lead-time bucket."""

    horizon: str
    count: int
    mae: float | None
    bias: float | None
    p90_abs: float | None
