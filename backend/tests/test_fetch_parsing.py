"""Unit tests for Elexon payload parsing. No network calls."""

from datetime import UTC, datetime

import pandas as pd
from fetch_data import clean_actuals, clean_forecasts, parse_actuals, parse_forecasts

WINDOW_START = datetime(2026, 1, 2, 0, 0, tzinfo=UTC)
WINDOW_END = datetime(2026, 2, 1, 23, 30, tzinfo=UTC)


def test_non_wind_rows_are_dropped() -> None:
    frame = parse_actuals(
        [
            {"fuelType": "CCGT", "startTime": "2026-01-02T00:00:00Z", "generation": 100},
            {"fuelType": "WIND", "startTime": "2026-01-02T00:00:00Z", "generation": 9000},
            {"fuelType": "WIND", "startTime": "2026-01-02T00:30:00Z", "generation": 9100},
        ]
    )
    cleaned = clean_actuals(frame, WINDOW_START, WINDOW_END)
    assert list(cleaned["generation_mw"]) == [9000.0, 9100.0]


def test_forecast_rows_at_or_before_publish_time_are_dropped() -> None:
    frame = parse_forecasts(
        [
            {
                "publishTime": "2026-01-02T09:30:00Z",
                "startTime": "2026-01-02T09:00:00Z",
                "generation": 1,
            },
            {
                "publishTime": "2026-01-02T09:30:00Z",
                "startTime": "2026-01-02T09:30:00Z",
                "generation": 2,
            },
            {
                "publishTime": "2026-01-02T09:30:00Z",
                "startTime": "2026-01-02T10:00:00Z",
                "generation": 3,
            },
        ]
    )
    cleaned = clean_forecasts(frame, WINDOW_START, WINDOW_END)
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["generation_mw"] == 3.0


def test_duplicates_keep_the_last_row() -> None:
    actuals = parse_actuals(
        [
            {"fuelType": "WIND", "startTime": "2026-01-02T01:00:00Z", "generation": 100},
            {"fuelType": "WIND", "startTime": "2026-01-02T01:00:00Z", "generation": 250},
        ]
    )
    cleaned_actuals = clean_actuals(actuals, WINDOW_START, WINDOW_END)
    assert len(cleaned_actuals) == 1
    assert cleaned_actuals.iloc[0]["generation_mw"] == 250.0

    forecasts = parse_forecasts(
        [
            {
                "publishTime": "2026-01-02T07:30:00Z",
                "startTime": "2026-01-02T12:00:00Z",
                "generation": 10,
            },
            {
                "publishTime": "2026-01-02T07:30:00Z",
                "startTime": "2026-01-02T12:00:00Z",
                "generation": 40,
            },
        ]
    )
    cleaned_forecasts = clean_forecasts(forecasts, WINDOW_START, WINDOW_END)
    assert len(cleaned_forecasts) == 1
    assert cleaned_forecasts.iloc[0]["generation_mw"] == 40.0


def test_rows_outside_the_target_window_are_dropped() -> None:
    actuals = parse_actuals(
        [
            {"fuelType": "WIND", "startTime": "2026-01-01T23:30:00Z", "generation": 1},
            {"fuelType": "WIND", "startTime": "2026-01-02T00:00:00Z", "generation": 2},
            {"fuelType": "WIND", "startTime": "2026-02-01T23:30:00Z", "generation": 3},
            {"fuelType": "WIND", "startTime": "2026-02-02T00:00:00Z", "generation": 4},
        ]
    )
    cleaned = clean_actuals(actuals, WINDOW_START, WINDOW_END)
    assert list(cleaned["generation_mw"]) == [2.0, 3.0]


def test_timestamps_are_utc() -> None:
    actuals = clean_actuals(
        parse_actuals(
            [{"fuelType": "WIND", "startTime": "2026-01-02T00:00:00+00:00", "generation": 5}]
        ),
        WINDOW_START,
        WINDOW_END,
    )
    start = actuals.iloc[0]["start_time"]
    assert isinstance(start, pd.Timestamp)
    assert start.tzinfo is not None
    assert start.utcoffset().total_seconds() == 0

    forecasts = clean_forecasts(
        parse_forecasts(
            [
                {
                    "publishTime": "2026-01-02T07:30:00+01:00",
                    "startTime": "2026-01-02T12:00:00Z",
                    "generation": 8,
                }
            ]
        ),
        WINDOW_START,
        WINDOW_END,
    )
    publish = forecasts.iloc[0]["publish_time"]
    assert publish == pd.Timestamp("2026-01-02T06:30:00Z")
    assert publish.utcoffset().total_seconds() == 0
