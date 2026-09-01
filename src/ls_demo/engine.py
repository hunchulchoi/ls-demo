from __future__ import annotations

import importlib
from collections.abc import Callable
from typing import Any

import pandas as pd


class EngineError(RuntimeError):
    pass


def load_engine(entrypoint: str) -> Callable[[pd.DataFrame], dict[str, Any]]:
    if not entrypoint:
        return demo_engine
    try:
        module_name, function_name = entrypoint.split(":", 1)
        function = getattr(importlib.import_module(module_name), function_name)
    except (ValueError, ImportError, AttributeError) as exc:
        raise EngineError(f"분석 엔진 진입점을 불러올 수 없습니다: {entrypoint}") from exc
    if not callable(function):
        raise EngineError(f"분석 엔진 진입점이 함수가 아닙니다: {entrypoint}")
    return function


def demo_engine(data: pd.DataFrame) -> dict[str, Any]:
    """연결 검증용 엔진. 실제 55개 수식 엔진으로 반드시 교체해야 한다."""
    if data.empty:
        raise EngineError("분석할 데이터가 없습니다.")
    first = float(data.iloc[0]["close"])
    last = float(data.iloc[-1]["close"])
    return {
        "engine": "DEMO_NOT_FOR_ANALYSIS",
        "row_count": len(data),
        "first_close": first,
        "last_close": last,
        "close_change_percent": ((last / first) - 1) * 100 if first else None,
    }
