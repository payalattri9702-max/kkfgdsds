"""Loader reads CSVs from DATA_DIR."""

import os

import pandas as pd
import pytest
from app.data.loader import _read_cached, load_actuals, load_forecasts


@pytest.fixture(autouse=True)
def _clear_loader_cache() -> None:
    _read_cached.cache_clear()


def test_loads_utc_timestamps_from_data_dir(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    pd.DataFrame(
        {"start_time": ["2026-01-02T00:00:00Z"], "generation_mw": [1200]}
    ).to_csv(tmp_path / "actuals.csv", index=False)
    pd.DataFrame(
        {
            "publish_time": ["2026-01-01T07:30:00Z"],
            "start_time": ["2026-01-02T00:00:00Z"],
            "generation_mw": [1100],
        }
    ).to_csv(tmp_path / "forecasts.csv", index=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))

    actuals = load_actuals()
    forecasts = load_forecasts()

    assert actuals.iloc[0]["generation_mw"] == 1200
    assert str(actuals.iloc[0]["start_time"]) == "2026-01-02 00:00:00+00:00"
    assert forecasts.iloc[0]["publish_time"].tzinfo is not None
    assert os.environ["DATA_DIR"] == str(tmp_path)


def test_missing_column_raises(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    pd.DataFrame({"start_time": ["2026-01-02T00:00:00Z"]}).to_csv(
        tmp_path / "actuals.csv", index=False
    )
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="generation_mw"):
        load_actuals()
