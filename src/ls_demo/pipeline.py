from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import uuid4

import pandas as pd

from .errors import PipelineError, failure_message
from .models import MarketDataRequest, PipelineResult
from .storage import RunStorage


class MarketDataSource(Protocol):
    def fetch_daily(self, request: MarketDataRequest) -> pd.DataFrame: ...


class ResultInterpreter(Protocol):
    def interpret(self, result: dict[str, Any]) -> str: ...


def run_pipeline(
    request: MarketDataRequest,
    source: MarketDataSource,
    engine: Callable[[pd.DataFrame], dict[str, Any]],
    interpreter: ResultInterpreter,
    storage: RunStorage,
) -> PipelineResult:
    request.validate()
    run_id = f"{datetime.now(UTC):%Y%m%d_%H%M%S}_{request.symbol}_{uuid4().hex[:8]}"
    directory = storage.begin(run_id, request.symbol, request.start_date, request.end_date)
    stage = "data"
    try:
        market_data = source.fetch_daily(request)
        storage.save_frame(directory, "market_data", market_data)

        stage = "engine"
        storage.set_stage(run_id, stage)
        engine_result = engine(market_data.copy())
        storage.save_json(directory, "engine_result", engine_result)

        stage = "llm"
        storage.set_stage(run_id, stage)
        interpretation = interpreter.interpret(engine_result)
        storage.save_text(directory, "interpretation", interpretation)
        storage.succeed(run_id)
        return PipelineResult(run_id, market_data, engine_result, interpretation, str(directory))
    except Exception as exc:
        storage.fail(run_id, stage, failure_message(stage))
        raise PipelineError(stage, run_id) from exc
