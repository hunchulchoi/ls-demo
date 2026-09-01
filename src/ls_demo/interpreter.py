from __future__ import annotations

import json
from typing import Any

from openai import OpenAI

SYSTEM_INSTRUCTION = """당신은 금융 시계열 분석 결과 설명자입니다.
제공된 계산 결과만 근거로 한국어로 설명하세요. 새로운 계산값을 만들어내거나
매수·매도 지시를 하지 마세요. 불확실성과 데이터 한계를 명시하세요."""


class OpenAIInterpreter:
    def __init__(self, api_key: str, model: str, base_url: str = ""):
        self.client = OpenAI(api_key=api_key, base_url=base_url or None)
        self.model = model

    def interpret(self, result: dict[str, Any]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {
                    "role": "user",
                    "content": "다음은 Python 분석 엔진이 먼저 계산한 결과입니다. 해석하세요.\n"
                    + json.dumps(result, ensure_ascii=False, default=str),
                },
            ],
        )
        text = response.choices[0].message.content
        if not text:
            raise RuntimeError("LLM 응답에 해석 문장이 없습니다.")
        return text
