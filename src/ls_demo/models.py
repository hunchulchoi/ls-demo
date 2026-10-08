from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import pandas as pd

from .errors import UserInputError


@dataclass(frozen=True)
class MarketDataRequest:
    symbol: str
    start_date: date
    end_date: date
    interval: str = "day"

    def validate(self) -> None:
        if not self.symbol.isdigit() or len(self.symbol) != 6:
            raise UserInputError("종목코드는 숫자 6자리여야 합니다.")
        if self.start_date > self.end_date:
            raise UserInputError("시작일은 종료일보다 늦을 수 없습니다.")
        if self.interval != "day":
            raise UserInputError("MVP에서는 일봉만 지원합니다.")


@dataclass
class PipelineResult:
    run_id: str
    market_data: pd.DataFrame
    engine_result: dict[str, Any]
    interpretation: str
    run_directory: str
