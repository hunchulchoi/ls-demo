from datetime import date

import pandas as pd
import pytest

from ls_demo.errors import PipelineError, failure_message
from ls_demo.models import MarketDataRequest
from ls_demo.pipeline import run_pipeline
from ls_demo.storage import RunStorage


class Source:
    def fetch_daily(self, request):
        return pd.DataFrame({"timestamp": ["2026-01-01"], "close": [100]})


class Interpreter:
    def interpret(self, result):
        assert result == {"signal": 1}
        return "해석"


class FailingInterpreter:
    def interpret(self, result):
        raise RuntimeError("LLM failure")


def test_pipeline_runs_engine_before_interpreter_and_saves_files(tmp_path):
    storage = RunStorage(str(tmp_path / "runs.duckdb"), str(tmp_path / "runs"))
    result = run_pipeline(
        MarketDataRequest("005930", date(2026, 1, 1), date(2026, 1, 2)),
        Source(),
        lambda frame: {"signal": len(frame)},
        Interpreter(),
        storage,
    )
    run_dir = tmp_path / "runs" / result.run_id
    assert (run_dir / "market_data.csv").exists()
    assert (run_dir / "engine_result.json").exists()
    assert (run_dir / "interpretation.txt").read_text(encoding="utf-8") == "해석"
    assert storage.recent_runs().iloc[0]["status"] == "success"


def test_pipeline_preserves_engine_result_when_llm_fails(tmp_path):
    storage = RunStorage(str(tmp_path / "runs.duckdb"), str(tmp_path / "runs"))
    with pytest.raises(PipelineError) as failure:
        run_pipeline(
            MarketDataRequest("005930", date(2026, 1, 1), date(2026, 1, 2)),
            Source(),
            lambda frame: {"signal": len(frame)},
            FailingInterpreter(),
            storage,
        )
    assert failure.value.stage == "llm"
    assert str(failure.value) == failure_message("llm")
    assert str(failure.value.__cause__) == "LLM failure"
    run = storage.recent_runs().iloc[0]
    assert run["status"] == "failed"
    assert run["stage"] == "llm"
    assert run["error_message"] == failure_message("llm")
    with storage._connect() as connection:
        saved_message = connection.execute("SELECT error_message FROM runs").fetchone()[0]
    assert saved_message == failure_message("llm")
    assert (tmp_path / "runs" / run["run_id"] / "engine_result.json").exists()
