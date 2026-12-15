import pytest

from jstock.sector import jquants_client


@pytest.fixture(autouse=True)
def _no_real_waits(monkeypatch):
    """テストではレートリミット用の待機を実際には行わない。"""
    monkeypatch.setattr(jquants_client.time, "sleep", lambda _sec: None)
    jquants_client._last_request_at.clear()
