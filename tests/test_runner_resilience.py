from unittest.mock import patch

import pandas as pd
import pytest
import requests

from jstock.config import Config
from jstock.runner import fetch_sector_momentum_map

_CONFIG = Config(jquants_api_key="dummy", discord_webhook_url=None, shikiho_data_path=None)


def _quotes(day: str) -> pd.DataFrame:
    return pd.DataFrame({"Code": ["10000"], "Date": [day], "Close": [100.0], "Volume": [1000.0]})


@patch("jstock.runner.fetch_listed_info", return_value=pd.DataFrame({"Code": ["10000"], "S33Nm": ["電気機器"]}))
@patch("jstock.runner.fetch_daily_quotes")
def test_one_failed_day_is_skipped(mock_quotes, _info):
    calls = {"n": 0}

    def fake(_key, day):
        calls["n"] += 1
        if calls["n"] == 3:
            raise requests.HTTPError("503 Server Error")
        return _quotes(day)

    mock_quotes.side_effect = fake
    fetch_sector_momentum_map(_CONFIG)  # 例外を投げずに完走すること
    assert calls["n"] > 3


@patch("jstock.runner.fetch_listed_info", return_value=pd.DataFrame({"Code": ["10000"], "S33Nm": ["電気機器"]}))
@patch("jstock.runner.fetch_daily_quotes", side_effect=requests.ConnectionError("down"))
def test_too_many_failed_days_raises(_quotes_mock, _info):
    with pytest.raises(RuntimeError):
        fetch_sector_momentum_map(_CONFIG)


@patch("jstock.runner.compute_sector_momentum", return_value=[])
@patch("jstock.runner.fetch_listed_info", return_value=pd.DataFrame())
@patch("jstock.runner.fetch_daily_quotes")
def test_cached_days_are_not_fetched_again(mock_quotes, _listed, _momentum, tmp_path, monkeypatch):
    monkeypatch.setenv("JQUANTS_CACHE_DIR", str(tmp_path))
    mock_quotes.return_value = pd.DataFrame(
        [{"Code": "72030", "Date": "2026-09-02", "Close": 100.0, "Volume": 10.0, "O": 99.0}]
    )
    fetch_sector_momentum_map(_CONFIG)
    first_calls = mock_quotes.call_count
    assert first_calls > 0
    assert len(list(tmp_path.glob("bars_*.csv.gz"))) == first_calls

    fetch_sector_momentum_map(_CONFIG)
    assert mock_quotes.call_count == first_calls  # 2回目は全日キャッシュから読む

    cached = pd.read_csv(next(tmp_path.glob("bars_*.csv.gz")), dtype={"Code": str})
    assert list(cached.columns) == ["Code", "Date", "Close", "Volume"]
    assert cached["Code"].iloc[0] == "72030"


def test_prune_cache_removes_old_days(tmp_path):
    from datetime import date

    from jstock.runner import _prune_cache

    (tmp_path / "bars_2026-01-01.csv.gz").write_text("x")
    (tmp_path / "bars_2026-09-01.csv.gz").write_text("x")
    _prune_cache(tmp_path, date(2026, 6, 1))
    assert [p.name for p in tmp_path.iterdir()] == ["bars_2026-09-01.csv.gz"]
