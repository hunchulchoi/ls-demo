from __future__ import annotations

STAGE_MESSAGES = {
    "data": "시세 데이터를 불러오지 못했습니다. 입력 데이터와 연결 설정을 확인해 주세요.",
    "engine": "분석 엔진 실행에 실패했습니다. 엔진 설정과 입력 데이터를 확인해 주세요.",
    "llm": "GPT 해석을 생성하지 못했습니다. API 설정을 확인한 뒤 다시 시도해 주세요.",
}
DEFAULT_MESSAGE = "분석 실행에 실패했습니다. 잠시 후 다시 시도해 주세요."


class UserInputError(ValueError):
    """Application-authored validation messages safe to display to the user."""


class PipelineError(RuntimeError):
    def __init__(self, stage: str, run_id: str):
        super().__init__(failure_message(stage))
        self.stage = stage
        self.run_id = run_id


def failure_message(stage: str | None = None) -> str:
    return STAGE_MESSAGES.get(stage, DEFAULT_MESSAGE)


def user_error_message(error: Exception, stage: str | None = None) -> str:
    if isinstance(error, UserInputError):
        return str(error)
    if isinstance(error, PipelineError):
        return failure_message(error.stage)
    return failure_message(stage)
