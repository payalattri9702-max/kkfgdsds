"""Shared query-parameter validation for the forecast endpoints."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from fastapi import HTTPException, Query

from app.core.selection import parse_gate_time
from app.data.loader import load_actuals

Mode = Literal["gate", "horizon"]
HORIZON_MIN = 0.0
HORIZON_MAX = 72.0


@dataclass(frozen=True)
class ResolvedQuery:
    """Selection parameters after defaults are filled from the dataset."""

    start: date
    end: date
    mode: Mode
    gate: str
    horizon_h: float


def selection_params(
    start: date | None = None,
    end: date | None = None,
    mode: Mode = "gate",
    gate: str = "09:20",
    horizon_h: float = 24,
) -> ResolvedQuery:
    """Validate /series and /metrics query parameters."""
    try:
        parse_gate_time(gate)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if horizon_h < HORIZON_MIN or horizon_h > HORIZON_MAX:
        raise HTTPException(
            status_code=422,
            detail=f"horizon_h must be between {HORIZON_MIN:g} and {HORIZON_MAX:g}",
        )
    return _resolve_dates(start, end, mode, gate, horizon_h)


_OPTIONAL_DATE = Query(default=None)


def date_params(
    start: date | None = _OPTIONAL_DATE,
    end: date | None = _OPTIONAL_DATE,
) -> tuple[date, date]:
    """Validate the delivery-day window used by /error-by-horizon."""
    resolved = _resolve_dates(start, end, "gate", "09:20", 24)
    return resolved.start, resolved.end


def _resolve_dates(
    start: date | None,
    end: date | None,
    mode: Mode,
    gate: str,
    horizon_h: float,
) -> ResolvedQuery:
    if load_actuals().empty:
        raise HTTPException(status_code=422, detail="No actuals are available")
    from app.services.analysis import available_delivery_days

    first, last = available_delivery_days()
    resolved_start = first if start is None else start
    resolved_end = last if end is None else end
    if resolved_start > resolved_end:
        raise HTTPException(status_code=422, detail="start must be on or before end")
    if resolved_start < first or resolved_end > last:
        raise HTTPException(
            status_code=422,
            detail=f"dates must be within {first.isoformat()} and {last.isoformat()}",
        )
    return ResolvedQuery(resolved_start, resolved_end, mode, gate, horizon_h)
