"""Load stored wind forecast and generation datasets."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ACTUALS_COLUMNS = ("start_time", "generation_mw")
FORECAST_COLUMNS = ("publish_time", "start_time", "generation_mw")


def data_dir() -> Path:
    """Directory holding actuals.csv and forecasts.csv.

    Uses DATA_DIR when set, otherwise backend/data next to the app package.
    """
    override = os.environ.get("DATA_DIR")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data"


def load_actuals() -> pd.DataFrame:
    """Return half-hourly actual generation with timezone-aware UTC timestamps."""
    return _load_csv("actuals.csv", ACTUALS_COLUMNS, ("start_time",)).copy()


def load_forecasts() -> pd.DataFrame:
    """Return hourly wind forecasts with timezone-aware UTC timestamps."""
    return _load_csv("forecasts.csv", FORECAST_COLUMNS, ("publish_time", "start_time")).copy()


def load_metadata() -> dict[str, Any]:
    """Return a copy of data/metadata.json."""
    return deepcopy(_read_metadata(str(data_dir())))


def _load_csv(
    filename: str, columns: tuple[str, ...], time_columns: tuple[str, ...]
) -> pd.DataFrame:
    return _read_cached(str(data_dir()), filename, columns, time_columns)


@lru_cache(maxsize=8)
def _read_cached(
    directory: str,
    filename: str,
    columns: tuple[str, ...],
    time_columns: tuple[str, ...],
) -> pd.DataFrame:
    path = Path(directory) / filename
    if not path.is_file():
        raise FileNotFoundError(f"Required data file not found: {path}")
    frame = pd.read_csv(path)
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(
            f"{path.name} is missing required columns: {', '.join(missing)}. "
            f"Expected: {', '.join(columns)}."
        )
    for column in time_columns:
        frame[column] = pd.to_datetime(frame[column], utc=True)
    frame["generation_mw"] = frame["generation_mw"].astype(float)
    return frame.loc[:, list(columns)].copy()


@lru_cache(maxsize=8)
def _read_metadata(directory: str) -> dict[str, Any]:
    path = Path(directory) / "metadata.json"
    if not path.is_file():
        raise FileNotFoundError(f"Required data file not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return payload
