from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any, Self

import httpx
import pandas as pd

from .models import MarketDataRequest


class LSAPIError(RuntimeError):
    pass


class LSSecuritiesClient:
    BASE_URL = "https://openapi.ls-sec.co.kr:8080"

    def __init__(self, app_key: str, app_secret: str, transport: httpx.BaseTransport | None = None):
        self.app_key = app_key
        self.app_secret = app_secret
        self._client = httpx.Client(base_url=self.BASE_URL, timeout=30, transport=transport)
        self._token: str | None = None
        self._token_expires_at = 0.0

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _access_token(self) -> str:
        now = datetime.now(UTC).timestamp()
        if self._token and now < self._token_expires_at - 60:
            return self._token
        response = self._client.post(
            "/oauth2/token",
            data={
                "grant_type": "client_credentials",
                "appkey": self.app_key,
                "appsecretkey": self.app_secret,
                "scope": "oob",
            },
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
        self._raise_for_api_error(response, "LS증권 인증")
        payload = response.json()
        self._token = payload.get("access_token")
        if not self._token:
            raise LSAPIError("LS증권 인증 응답에 접근 토큰이 없습니다.")
        self._token_expires_at = now + int(payload.get("expires_in", 3600))
        return self._token

    def fetch_daily(self, request: MarketDataRequest) -> pd.DataFrame:
        request.validate()
        rows: list[dict[str, Any]] = []
        continuation_date = ""
        continuation_key = ""
        for page in range(20):
            body = {
                "t8410InBlock": {
                    "shcode": request.symbol,
                    "gubun": "2",
                    "qrycnt": 500,
                    "sdate": request.start_date.strftime("%Y%m%d"),
                    "edate": request.end_date.strftime("%Y%m%d"),
                    "cts_date": continuation_date,
                    "comp_yn": "N",
                    "sujung": "Y",
                }
            }
            response = self._client.post(
                "/stock/chart",
                json=body,
                headers={
                    "content-type": "application/json; charset=utf-8",
                    "authorization": f"Bearer {self._access_token()}",
                    "tr_cd": "t8410",
                    "tr_cont": "Y" if page else "N",
                    "tr_cont_key": continuation_key,
                },
            )
            self._raise_for_api_error(response, "LS증권 일봉 조회")
            payload = response.json()
            self._raise_for_business_error(payload, "LS증권 일봉 조회")
            rows.extend(payload.get("t8410OutBlock1", []))
            continuation_date = str(payload.get("t8410OutBlock", {}).get("cts_date", "")).strip()
            continuation_key = response.headers.get("tr_cont_key", "")
            has_more = response.headers.get("tr_cont", "N") == "Y" and bool(continuation_date)
            if not has_more:
                break
            time.sleep(1.05)
        if not rows:
            raise LSAPIError("지정한 조건의 일봉 데이터가 없습니다.")
        return self._normalize(rows, request.symbol)

    @staticmethod
    def _raise_for_business_error(payload: dict[str, Any], operation: str) -> None:
        code = str(payload.get("rsp_cd", "")).strip()
        if code and code != "00000":
            message = str(payload.get("rsp_msg", "알 수 없는 업무 오류"))[:500]
            raise LSAPIError(f"{operation} 실패 ({code}): {message}")

    @staticmethod
    def _normalize(rows: list[dict[str, Any]], symbol: str) -> pd.DataFrame:
        frame = pd.DataFrame(rows).rename(
            columns={
                "date": "timestamp",
                "open": "open",
                "high": "high",
                "low": "low",
                "close": "close",
                "jdiff_vol": "volume",
            }
        )
        required = ["timestamp", "open", "high", "low", "close", "volume"]
        missing = [column for column in required if column not in frame.columns]
        if missing:
            raise LSAPIError(f"LS증권 응답 필드가 부족합니다: {', '.join(missing)}")
        frame = frame[required].copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], format="%Y%m%d")
        for column in ["open", "high", "low", "close", "volume"]:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        frame["series_id"] = symbol
        return frame.sort_values("timestamp").drop_duplicates("timestamp").reset_index(drop=True)

    @staticmethod
    def _raise_for_api_error(response: httpx.Response, operation: str) -> None:
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            detail = response.text[:500]
            raise LSAPIError(f"{operation} 실패 ({response.status_code}): {detail}") from exc
