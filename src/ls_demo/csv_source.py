from __future__ import annotations

from typing import BinaryIO, ClassVar

import pandas as pd

from .models import MarketDataRequest


class CSVDataError(ValueError):
    pass


class CSVDataSource:
    REQUIRED: ClassVar = ["timestamp", "open", "high", "low", "close", "volume"]

    def __init__(self, file: BinaryIO):
        self.file = file

    def fetch_daily(self, request: MarketDataRequest) -> pd.DataFrame:
        try:
            self.file.seek(0)
            frame = pd.read_csv(self.file)
        except Exception as exc:
            raise CSVDataError(f"CSV 파일을 읽을 수 없습니다: {exc}") from exc
        missing = [column for column in self.REQUIRED if column not in frame.columns]
        if missing:
            raise CSVDataError("CSV 필수 열이 없습니다: " + ", ".join(missing))
        frame = frame[self.REQUIRED].copy()
        frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="raise")
        for column in ["open", "high", "low", "close", "volume"]:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
        frame = frame[
            (frame["timestamp"].dt.date >= request.start_date)
            & (frame["timestamp"].dt.date <= request.end_date)
        ]
        if frame.empty:
            raise CSVDataError("지정한 기간에 해당하는 CSV 데이터가 없습니다.")
        frame["series_id"] = request.symbol
        return frame.sort_values("timestamp").drop_duplicates("timestamp").reset_index(drop=True)
