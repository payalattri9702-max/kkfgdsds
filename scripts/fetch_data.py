"""Download GB wind actuals and forecasts from the Elexon BMRS public API.

Writes cleaned CSVs and a small metadata file. Network access is isolated from
the parsing helpers so those helpers can be unit tested without HTTP.
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pandas as pd

ACTUALS_URL = "https://data.elexon.co.uk/bmrs/api/v1/datasets/FUELHH/stream"
FORECASTS_URL = "https://data.elexon.co.uk/bmrs/api/v1/datasets/WINDFOR/stream"

DEFAULT_ACTUALS_FROM = date(2026, 1, 1)
DEFAULT_ACTUALS_TO = date(2026, 2, 2)
DEFAULT_PUBLISH_FROM = "2025-12-29T00:00:00Z"
DEFAULT_PUBLISH_TO = "2026-02-01T23:59:00Z"
DEFAULT_TARGET_START = "2026-01-02T00:00:00Z"
DEFAULT_TARGET_END = "2026-02-01T23:30:00Z"

TIMEOUT_SECONDS = 30.0
MAX_ATTEMPTS = 3
ACTUALS_COLUMNS = ["start_time", "generation_mw"]
FORECAST_COLUMNS = ["publish_time", "start_time", "generation_mw"]

logger = logging.getLogger(__name__)


def parse_utc(value: str) -> datetime:
    """Parse an ISO-8601 timestamp into a timezone-aware UTC datetime."""
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def format_utc(value: datetime) -> str:
    """Format a datetime as an ISO-8601 UTC string ending in Z."""
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def iter_dates(start: date, end: date) -> list[date]:
    """Return every calendar date from start through end, inclusive."""
    if end < start:
        raise ValueError(f"end date {end} is before start date {start}")
    days: list[date] = []
    current = start
    while current <= end:
        days.append(current)
        current += timedelta(days=1)
    return days


def build_actuals_params(settlement_date: date) -> dict[str, str]:
    """Query parameters for one settlement day of national wind generation."""
    day = settlement_date.isoformat()
    return {
        "settlementDateFrom": day,
        "settlementDateTo": day,
        "fuelType": "WIND",
    }


def build_forecast_params(publish_from: datetime, publish_to: datetime) -> dict[str, str]:
    """Query parameters for one publish-time window of wind forecasts."""
    return {
        "publishDateTimeFrom": format_utc(publish_from),
        "publishDateTimeTo": format_utc(publish_to),
    }


def forecast_chunks(
    publish_from: datetime, publish_to: datetime
) -> list[tuple[datetime, datetime]]:
    """Split a publish-time range into one-day inclusive chunks."""
    if publish_to < publish_from:
        raise ValueError("forecast publish end is before the start")
    chunks: list[tuple[datetime, datetime]] = []
    cursor = publish_from
    while cursor <= publish_to:
        day_end = datetime(
            cursor.year, cursor.month, cursor.day, 23, 59, tzinfo=UTC
        )
        chunk_end = min(day_end, publish_to)
        chunks.append((cursor, chunk_end))
        cursor = datetime(cursor.year, cursor.month, cursor.day, tzinfo=UTC) + timedelta(days=1)
    return chunks


def _generation(record: dict[str, object]) -> float | None:
    value = record.get("generation")
    if value is None or value == "":
        return None
    return float(value)  # type: ignore[arg-type]


def parse_actuals(records: list[dict[str, object]]) -> pd.DataFrame:
    """Turn raw FUELHH records into start time and generation, keeping WIND only."""
    rows: list[dict[str, object]] = []
    for record in records:
        if record.get("fuelType") != "WIND":
            continue
        generation = _generation(record)
        start_time = record.get("startTime")
        if generation is None or not isinstance(start_time, str):
            continue
        rows.append({"start_time": parse_utc(start_time), "generation_mw": generation})
    return pd.DataFrame(rows, columns=ACTUALS_COLUMNS)


def parse_forecasts(records: list[dict[str, object]]) -> pd.DataFrame:
    """Turn raw WINDFOR records into publish time, start time, and generation."""
    rows: list[dict[str, object]] = []
    for record in records:
        generation = _generation(record)
        publish_time = record.get("publishTime")
        start_time = record.get("startTime")
        if (
            generation is None
            or not isinstance(publish_time, str)
            or not isinstance(start_time, str)
        ):
            continue
        rows.append(
            {
                "publish_time": parse_utc(publish_time),
                "start_time": parse_utc(start_time),
                "generation_mw": generation,
            }
        )
    return pd.DataFrame(rows, columns=FORECAST_COLUMNS)


def clean_actuals(
    frame: pd.DataFrame,
    window_start: datetime,
    window_end: datetime,
) -> pd.DataFrame:
    """Keep target-window rows, drop duplicate settlement periods, and sort."""
    if frame.empty:
        return frame.loc[:, ACTUALS_COLUMNS].copy()
    kept = frame.loc[
        (frame["start_time"] >= window_start) & (frame["start_time"] <= window_end)
    ]
    cleaned = kept.drop_duplicates(subset=["start_time"], keep="last")
    return cleaned.sort_values("start_time").reset_index(drop=True)


def clean_forecasts(
    frame: pd.DataFrame,
    window_start: datetime,
    window_end: datetime,
) -> pd.DataFrame:
    """Drop non-forecast and out-of-window rows, de-duplicate, and sort."""
    if frame.empty:
        return frame.loc[:, FORECAST_COLUMNS].copy()
    kept = frame.loc[
        (frame["start_time"] > frame["publish_time"])
        & (frame["start_time"] >= window_start)
        & (frame["start_time"] <= window_end)
    ]
    cleaned = kept.drop_duplicates(subset=["publish_time", "start_time"], keep="last")
    return cleaned.sort_values(["publish_time", "start_time"]).reset_index(drop=True)


def _records_to_csv(frame: pd.DataFrame, path: Path, time_columns: list[str]) -> None:
    output = frame.copy()
    for column in time_columns:
        output[column] = output[column].map(format_utc)
    output.to_csv(path, index=False)


def _extreme(frame: pd.DataFrame, column: str, how: str) -> str | None:
    if frame.empty:
        return None
    value = frame[column].min() if how == "min" else frame[column].max()
    return format_utc(value.to_pydatetime())


def build_metadata(
    actuals: pd.DataFrame,
    forecasts: pd.DataFrame,
    window_start: datetime,
    window_end: datetime,
    fetched_at: datetime,
) -> dict[str, object]:
    """Summarise the files written by one download run."""
    return {
        "fetched_at": format_utc(fetched_at),
        "sources": {
            "actuals": ACTUALS_URL,
            "forecasts": FORECASTS_URL,
        },
        "target_window": {
            "start": format_utc(window_start),
            "end": format_utc(window_end),
        },
        "actuals": {
            "row_count": int(len(actuals)),
            "min_start_time": _extreme(actuals, "start_time", "min"),
            "max_start_time": _extreme(actuals, "start_time", "max"),
        },
        "forecasts": {
            "row_count": int(len(forecasts)),
            "min_publish_time": _extreme(forecasts, "publish_time", "min"),
            "max_publish_time": _extreme(forecasts, "publish_time", "max"),
            "min_start_time": _extreme(forecasts, "start_time", "min"),
            "max_start_time": _extreme(forecasts, "start_time", "max"),
        },
    }


def fetch_json(client: httpx.Client, url: str, params: dict[str, str]) -> list[dict[str, object]]:
    """GET a JSON array, retrying transport failures and 5xx responses."""
    delay = 1.0
    last_error: Exception | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = client.get(url, params=params)
            if response.status_code >= 500:
                response.raise_for_status()
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, list):
                raise ValueError(f"{url} returned {type(payload).__name__}, expected a list")
            return payload
        except (httpx.TransportError, httpx.HTTPStatusError, ValueError) as exc:
            last_error = exc
            if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code < 500:
                raise
            if attempt == MAX_ATTEMPTS:
                break
            logger.warning(
                "Request failed (%s/%s) for %s: %s; retrying in %.0fs",
                attempt,
                MAX_ATTEMPTS,
                url,
                exc,
                delay,
            )
            time.sleep(delay)
            delay *= 2
    assert last_error is not None
    raise last_error


def download(
    out_dir: Path,
    actuals_from: date,
    actuals_to: date,
    publish_from: datetime,
    publish_to: datetime,
    window_start: datetime,
    window_end: datetime,
) -> dict[str, object]:
    """Fetch, clean, and write actuals, forecasts, and metadata."""
    out_dir.mkdir(parents=True, exist_ok=True)
    actual_frames: list[pd.DataFrame] = []
    forecast_frames: list[pd.DataFrame] = []
    with httpx.Client(timeout=TIMEOUT_SECONDS) as client:
        for settlement_date in iter_dates(actuals_from, actuals_to):
            params = build_actuals_params(settlement_date)
            records = fetch_json(client, ACTUALS_URL, params)
            logger.info(
                "Actuals %s: %s rows",
                settlement_date.isoformat(),
                len(records),
            )
            actual_frames.append(parse_actuals(records))
        for chunk_start, chunk_end in forecast_chunks(publish_from, publish_to):
            params = build_forecast_params(chunk_start, chunk_end)
            records = fetch_json(client, FORECASTS_URL, params)
            logger.info(
                "Forecasts %s to %s: %s rows",
                format_utc(chunk_start),
                format_utc(chunk_end),
                len(records),
            )
            forecast_frames.append(parse_forecasts(records))

    actuals = clean_actuals(pd.concat(actual_frames, ignore_index=True), window_start, window_end)
    forecasts = clean_forecasts(
        pd.concat(forecast_frames, ignore_index=True), window_start, window_end
    )
    _records_to_csv(actuals, out_dir / "actuals.csv", ["start_time"])
    _records_to_csv(forecasts, out_dir / "forecasts.csv", ["publish_time", "start_time"])
    metadata = build_metadata(actuals, forecasts, window_start, window_end, datetime.now(UTC))
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    logger.info(
        "Wrote %s actual rows and %s forecast rows to %s",
        len(actuals),
        len(forecasts),
        out_dir,
    )
    return metadata


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=Path("backend/data"))
    parser.add_argument("--actuals-from", type=date.fromisoformat, default=DEFAULT_ACTUALS_FROM)
    parser.add_argument("--actuals-to", type=date.fromisoformat, default=DEFAULT_ACTUALS_TO)
    parser.add_argument("--publish-from", type=parse_utc, default=DEFAULT_PUBLISH_FROM)
    parser.add_argument("--publish-to", type=parse_utc, default=DEFAULT_PUBLISH_TO)
    parser.add_argument("--target-start", type=parse_utc, default=DEFAULT_TARGET_START)
    parser.add_argument("--target-end", type=parse_utc, default=DEFAULT_TARGET_END)
    return parser


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    args = _build_parser().parse_args(argv)
    download(
        out_dir=args.out_dir,
        actuals_from=args.actuals_from,
        actuals_to=args.actuals_to,
        publish_from=args.publish_from,
        publish_to=args.publish_to,
        window_start=args.target_start,
        window_end=args.target_end,
    )


if __name__ == "__main__":
    main()
