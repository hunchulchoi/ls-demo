from datetime import date

import pandas as pd

from ls_demo.errors import failure_message
from ls_demo.storage import RunStorage


def test_history_converts_legacy_utc_time_and_hides_raw_errors(tmp_path):
    storage = RunStorage(str(tmp_path / "runs.duckdb"), str(tmp_path / "runs"))
    storage.begin("legacy", "005930", date(2026, 1, 1), date(2026, 1, 2))
    storage.fail("legacy", "llm", "provider response: secret-token, internal URL")
    with storage._connect() as connection:
        connection.execute("UPDATE runs SET created_at = TIMESTAMP '2026-10-07 18:30:00'")

    run = storage.recent_runs().iloc[0]
    assert run["created_at"] == pd.Timestamp("2026-10-08 03:30:00", tz="Asia/Seoul")
    assert run["error_message"] == failure_message("llm")


def test_empty_history_supports_korean_time_format(tmp_path):
    storage = RunStorage(str(tmp_path / "runs.duckdb"), str(tmp_path / "runs"))
    history = storage.recent_runs()
    assert history.empty
    assert str(history["created_at"].dt.tz) == "Asia/Seoul"
    assert history["created_at"].dt.strftime("%Y-%m-%d %H:%M:%S").empty
