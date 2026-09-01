import json
from datetime import date

import httpx
import pytest

from ls_demo.ls_client import LSAPIError, LSSecuritiesClient
from ls_demo.models import MarketDataRequest


def test_fetch_daily_authenticates_and_normalizes():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/token":
            assert b"grant_type=client_credentials" in request.content
            assert b"appkey=key" in request.content
            assert b"appsecretkey=secret" in request.content
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        assert request.headers["tr_cd"] == "t8410"
        assert request.headers["authorization"] == "Bearer token"
        assert request.url.path == "/stock/chart"
        body = json.loads(request.content)
        assert body["t8410InBlock"]["qrycnt"] == 500
        return httpx.Response(
            200,
            json={
                "t8410OutBlock1": [
                    {
                        "date": "20260831",
                        "open": "110",
                        "high": "115",
                        "low": "105",
                        "close": "108",
                        "jdiff_vol": "20",
                    },
                    {
                        "date": "20260830",
                        "open": "100",
                        "high": "112",
                        "low": "99",
                        "close": "110",
                        "jdiff_vol": "10",
                    },
                ]
            },
        )

    with LSSecuritiesClient("key", "secret", httpx.MockTransport(handler)) as client:
        frame = client.fetch_daily(MarketDataRequest("078020", date(2026, 8, 1), date(2026, 9, 1)))

    assert frame["timestamp"].is_monotonic_increasing
    assert frame.columns.tolist() == [
        "timestamp",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "series_id",
    ]
    assert frame.iloc[0]["series_id"] == "078020"


def test_fetch_daily_raises_business_error():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/token":
            return httpx.Response(200, json={"access_token": "token", "expires_in": 3600})
        return httpx.Response(200, json={"rsp_cd": "ERROR", "rsp_msg": "잘못된 요청"})

    with (
        LSSecuritiesClient("key", "secret", httpx.MockTransport(handler)) as client,
        pytest.raises(LSAPIError, match="ERROR"),
    ):
        client.fetch_daily(MarketDataRequest("078020", date(2026, 8, 1), date(2026, 9, 1)))
