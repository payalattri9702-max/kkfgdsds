"""HTTP routes for the Wind Forecast Monitor API."""

from fastapi import APIRouter, Depends

from app.api.deps import date_params, selection_params
from app.models import (
    HealthResponse,
    HorizonBucket,
    MetaResponse,
    MetricsResponse,
    ResolvedQuery,
    SeriesResponse,
)
from app.services.analysis import build_error_by_horizon, build_meta, build_metrics, build_series

router = APIRouter(prefix="/api")
_selection = Depends(selection_params)
_dates = Depends(date_params)


@router.get("/health", response_model=HealthResponse, summary="Liveness check")
def health() -> HealthResponse:
    """Report that the API process is serving requests."""
    return HealthResponse(status="ok")


@router.get(
    "/meta",
    response_model=MetaResponse,
    tags=["meta"],
    summary="Dataset bounds and presets",
    description=(
        "Delivery days covered by the stored files, auction gate presets, and download provenance."
    ),
)
def meta() -> MetaResponse:
    """Return the dates, defaults, and source metadata the UI needs before querying."""
    return build_meta()


@router.get(
    "/series",
    response_model=SeriesResponse,
    tags=["forecasts"],
    summary="Selected forecast and actual generation",
    description=(
        "One forecast per target hour, chosen either at a UK gate time or by minimum horizon, "
        "plus the half-hourly actuals for the chart."
    ),
)
def series(params: ResolvedQuery = _selection) -> SeriesResponse:
    """Return the joined hourly forecast and the half-hourly actual series."""
    return build_series(params)


@router.get(
    "/metrics",
    response_model=MetricsResponse,
    tags=["accuracy"],
    summary="Accuracy of the selected forecast",
    description=(
        "Error summary, asymmetric cover, hour-of-day and daily breakdowns, and an error histogram."
    ),
)
def metrics(params: ResolvedQuery = _selection) -> MetricsResponse:
    """Return accuracy metrics for the same selection used by /series."""
    return build_metrics(params)


@router.get(
    "/error-by-horizon",
    response_model=list[HorizonBucket],
    tags=["accuracy"],
    summary="Error by forecast lead time",
    description="Uses every stored forecast in the date window, not only the selected publish.",
)
def horizon_errors(dates: tuple = _dates) -> list[HorizonBucket]:
    """Return the six lead-time buckets for the requested delivery days."""
    start, end = dates
    return build_error_by_horizon(start, end)
