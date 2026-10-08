import pytest

from ls_demo.errors import (
    PipelineError,
    UserInputError,
    failure_message,
    user_error_message,
)


@pytest.mark.parametrize("stage", ["data", "engine", "llm", None, "unknown"])
def test_ui_hides_raw_exception_details(stage):
    error = ValueError("secret API key and raw provider response")
    assert user_error_message(error, stage) == failure_message(stage)


def test_ui_uses_pipeline_failure_stage():
    assert user_error_message(PipelineError("llm", "run"), "data") == failure_message("llm")


def test_ui_preserves_application_validation_guidance():
    error = UserInputError("CSV 파일을 선택하세요.")
    assert user_error_message(error) == "CSV 파일을 선택하세요."
