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
