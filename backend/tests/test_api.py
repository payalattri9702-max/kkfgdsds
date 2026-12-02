"""API tests against a tiny fixture dataset, plus one real-data smoke test."""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

import pandas as pd
import pytest
from app.data.loader import _read_cached, _read_metadata
from app.main import app
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
BUCKETS = ["0-6", "6-12", "12-24", "24-36", "36-48", "48+"]
SUMMARY_KEYS = {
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
}
COVER_KEYS = {
    "shortfall_risk_mw",
    "surplus_risk_mw",
    "bias_mw",
    "p90_abs_mw",
    "quantile",
}


def _clear_caches() -> None:
    _read_cached.cache_clear()
    _read_metadata.cache_clear()


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    actuals = []
    for day, base in (("2026-01-02", 1000), ("2026-01-03", 1300)):
        for minutes, extra in ((0, 0), (30, 100), (60, 200)):
            stamp = pd.Timestamp(f"{day}T00:00:00Z") + pd.Timedelta(minutes=minutes)
            actuals.append((stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), base + extra))
    pd.DataFrame(actuals, columns=["start_time", "generation_mw"]).to_csv(
        tmp_path / "actuals.csv", index=False
    )
    forecasts = []
    starts = (
        "2026-01-02T00:00:00Z",
        "2026-01-02T01:00:00Z",
        "2026-01-03T00:00:00Z",
        "2026-01-03T01:00:00Z",
    )
    for start in starts:
        target = pd.Timestamp(start)
        forecasts.append((target - pd.Timedelta(hours=24), target, 10))
        forecasts.append((target - pd.Timedelta(hours=16, minutes=30), target, 20))
        forecasts.append((target - pd.Timedelta(hours=14, minutes=30), target, 30))
    pd.DataFrame(
        {
            "publish_time": [row[0].strftime("%Y-%m-%dT%H:%M:%SZ") for row in forecasts],
            "start_time": [row[1].strftime("%Y-%m-%dT%H:%M:%SZ") for row in forecasts],
            "generation_mw": [row[2] for row in forecasts],
        }
    ).to_csv(tmp_path / "forecasts.csv", index=False)
    (tmp_path / "metadata.json").write_text(
        json.dumps(
            {
                "fetched_at": "2026-03-01T00:00:00Z",
                "sources": {
                    "actuals": "https://example.test/actuals",
                    "forecasts": "https://example.test/forecasts",
                },
                "actuals": {"row_count": len(actuals)},
                "forecasts": {"row_count": len(forecasts)},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    _clear_caches()
    return TestClient(app)


def _no_nan(value: object) -> None:
    if isinstance(value, float):
        assert not math.isnan(value)
    elif isinstance(value, dict):
        for item in value.values():
            _no_nan(item)
    elif isinstance(value, list):
        for item in value:
            _no_nan(item)


def test_meta(client: TestClient) -> None:
    response = client.get("/api/meta")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] == {"start_date": "2026-01-02", "end_date": "2026-01-03"}
    assert body["gate_presets"] == [
        {"label": "EPEX 60-min auction", "time": "09:20"},
        {"label": "N2EX day-ahead auction", "time": "09:50"},
    ]
    assert body["defaults"] == {"mode": "gate", "gate": "09:20", "horizon_h": 24}


def test_series_default_respects_gate_cutoff(client: TestClient) -> None:
    response = client.get("/api/series")
    assert response.status_code == 200
    forecasts = response.json()["forecasts"]
    times = [row["time"] for row in forecasts]
    assert times == sorted(times)
    assert forecasts
    for row in forecasts:
        target = datetime.fromisoformat(row["time"].replace("Z", "+00:00"))
        cutoff = datetime.combine(
            target.date() - timedelta(days=1), time(9, 20), tzinfo=UTC
        )
        published = datetime.fromisoformat(row["published_at"].replace("Z", "+00:00"))
        assert published <= cutoff


def test_series_horizon_mode_keeps_minimum_lead(client: TestClient) -> None:
    response = client.get("/api/series", params={"mode": "horizon", "horizon_h": 24})
    assert response.status_code == 200
    forecasts = response.json()["forecasts"]
    assert forecasts
    assert all(row["horizon_h"] >= 24 for row in forecasts)


def test_metrics_has_numeric_or_null_values(client: TestClient) -> None:
    response = client.get("/api/metrics")
    assert response.status_code == 200
    body = response.json()
    assert set(body["summary"]) == SUMMARY_KEYS
    assert set(body["cover"]) == COVER_KEYS
    _no_nan(body)
    assert "NaN" not in response.text


def test_error_by_horizon_bucket_order(client: TestClient) -> None:
    response = client.get("/api/error-by-horizon")
    assert response.status_code == 200
    assert [row["horizon"] for row in response.json()] == BUCKETS


@pytest.mark.parametrize(
    ("params", "message"),
    [
        ({"start": "2026-01-03", "end": "2026-01-02"}, "start must be on or before end"),
        ({"start": "2026-01-01"}, "dates must be within"),
        ({"gate": "9.20"}, "HH:MM"),
        ({"horizon_h": 100}, "horizon_h"),
        ({"mode": "foo"}, None),
    ],
)
def test_invalid_query_is_422(client: TestClient, params: dict, message: str | None) -> None:
    response = client.get("/api/series", params=params)
    assert response.status_code == 422
    if message is not None:
        assert message in response.text


def test_real_january_15_gates(monkeypatch: pytest.MonkeyPatch) -> None:
    actuals = ROOT / "backend" / "data" / "actuals.csv"
    forecasts = ROOT / "backend" / "data" / "forecasts.csv"
    if not actuals.is_file() or not forecasts.is_file():
        pytest.skip("real data files are missing")
    monkeypatch.delenv("DATA_DIR", raising=False)
    _clear_caches()
    client = TestClient(app)
    day = {"start": "2026-01-15", "end": "2026-01-15"}
    early = client.get("/api/series", params={**day, "gate": "09:20"})
    late = client.get("/api/series", params={**day, "gate": "09:50"})
    assert early.status_code == 200
    assert late.status_code == 200
    assert {row["published_at"] for row in early.json()["forecasts"]} == {"2026-01-14T07:30:00Z"}
    assert {row["published_at"] for row in late.json()["forecasts"]} == {"2026-01-14T09:30:00Z"}
