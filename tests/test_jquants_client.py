from unittest.mock import MagicMock, patch

import pandas as pd

from jstock.sector.jquants_client import (
    fetch_daily_quotes,
    fetch_listed_info,
    sector_by_code_from_listed_info,
)


def _fake_response(payload: dict) -> MagicMock:
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    return resp


@patch("jstock.sector.jquants_client.requests.get")
def test_get_paginated_follows_pagination_key(mock_get: MagicMock):
    mock_get.side_effect = [
        _fake_response({"data": [{"Code": "10000"}], "pagination_key": "next"}),
        _fake_response({"data": [{"Code": "20000"}]}),
    ]
    df = fetch_listed_info("dummy-key")
    assert mock_get.call_count == 2
    assert list(df["Code"]) == ["10000", "20000"]


@patch("jstock.sector.jquants_client.requests.get")
def test_fetch_daily_quotes_renames_close_and_volume(mock_get: MagicMock):
    mock_get.return_value = _fake_response(
        {"data": [{"Code": "10000", "Date": "2026-06-19", "C": 1500.0, "Vo": 2000.0}]}
    )
    df = fetch_daily_quotes("dummy-key", "2026-06-19")
    assert "Close" in df.columns
    assert "Volume" in df.columns
    assert df.loc[0, "Close"] == 1500.0
    assert df.loc[0, "Volume"] == 2000.0


def test_sector_by_code_from_listed_info_maps_s33nm():
    listed_info = pd.DataFrame({"Code": ["10000", "20000"], "S33Nm": ["電気機器", "食料品"]})
    mapping = sector_by_code_from_listed_info(listed_info)
    assert mapping == {"10000": "電気機器", "20000": "食料品"}


def test_sector_by_code_from_listed_info_empty_input_returns_empty_dict():
    assert sector_by_code_from_listed_info(pd.DataFrame()) == {}


def _status_response(status: int) -> MagicMock:
    resp = MagicMock()
    resp.status_code = status
    resp.headers = {}
    return resp


@patch("jstock.sector.jquants_client.time.sleep")
@patch("jstock.sector.jquants_client.requests.get")
def test_retries_on_5xx_then_succeeds(mock_get: MagicMock, _sleep: MagicMock):
    ok = _fake_response({"data": [{"Code": "10000"}]})
    ok.status_code = 200
    mock_get.side_effect = [_status_response(503), ok]
    df = fetch_listed_info("dummy-key")
    assert mock_get.call_count == 2
    assert list(df["Code"]) == ["10000"]


@patch("jstock.sector.jquants_client.time.sleep")
@patch("jstock.sector.jquants_client.requests.get")
def test_retries_on_timeout_then_succeeds(mock_get: MagicMock, _sleep: MagicMock):
    import requests

    ok = _fake_response({"data": [{"Code": "10000"}]})
    ok.status_code = 200
    mock_get.side_effect = [requests.Timeout(), ok]
    df = fetch_listed_info("dummy-key")
    assert mock_get.call_count == 2
    assert list(df["Code"]) == ["10000"]


@patch("jstock.sector.jquants_client.requests.get")
def test_429_waits_at_least_a_minute_before_retry(mock_get: MagicMock):
    ok = _fake_response({"data": [{"Code": "10000"}]})
    ok.status_code = 200
    mock_get.side_effect = [_status_response(429), ok]
    waits: list[float] = []
    with patch("jstock.sector.jquants_client.time.sleep", side_effect=waits.append):
        fetch_listed_info("dummy-key")
    assert max(waits) >= 60


def test_plan_requests_are_spaced_for_free_plan_limit():
    from jstock.sector import jquants_client

    # Free(5回/分)なら12秒以上空ける。財務枠(60回/分)は約1秒。
    assert jquants_client._min_interval_sec("https://api.jquants.com/v2/equities/bars/daily") >= 12
    assert jquants_client._min_interval_sec("https://api.jquants.com/v2/fins/summary") < 2
