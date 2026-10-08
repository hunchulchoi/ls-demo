from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from .errors import failure_message


class RunStorage:
    def __init__(self, database_path: str, runs_path: str):
        self.database_path = Path(database_path)
        self.runs_path = Path(runs_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.runs_path.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> duckdb.DuckDBPyConnection:
        return duckdb.connect(str(self.database_path))

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS runs (
                    run_id VARCHAR PRIMARY KEY,
                    created_at TIMESTAMP,
                    symbol VARCHAR,
                    start_date DATE,
                    end_date DATE,
                    status VARCHAR,
                    stage VARCHAR,
                    error_message VARCHAR,
                    run_directory VARCHAR
                )
            """)

    def begin(self, run_id: str, symbol: str, start_date: object, end_date: object) -> Path:
        directory = self.runs_path / run_id
        directory.mkdir(parents=True, exist_ok=False)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    run_id,
                    datetime.now(UTC),
                    symbol,
                    start_date,
                    end_date,
                    "running",
                    "data",
                    None,
                    str(directory),
                ],
            )
        return directory

    def set_stage(self, run_id: str, stage: str) -> None:
        with self._connect() as connection:
            connection.execute("UPDATE runs SET stage = ? WHERE run_id = ?", [stage, run_id])

    def succeed(self, run_id: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE runs SET status = 'success', stage = 'complete' WHERE run_id = ?", [run_id]
            )

    def fail(self, run_id: str, stage: str, message: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE runs SET status = 'failed', stage = ?, error_message = ? WHERE run_id = ?",
                [stage, message[:2000], run_id],
            )

    @staticmethod
    def save_frame(directory: Path, name: str, frame: pd.DataFrame) -> None:
        frame.to_csv(directory / f"{name}.csv", index=False, encoding="utf-8-sig")

    @staticmethod
    def save_json(directory: Path, name: str, value: dict[str, Any]) -> None:
        (directory / f"{name}.json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )

    @staticmethod
    def save_text(directory: Path, name: str, value: str) -> None:
        (directory / f"{name}.txt").write_text(value, encoding="utf-8")

    def recent_runs(self, limit: int = 20) -> pd.DataFrame:
        with self._connect() as connection:
            runs = connection.execute(
                "SELECT * FROM runs ORDER BY created_at DESC LIMIT ?", [limit]
            ).df()
        # TIMESTAMP stores UTC without timezone metadata, including historical rows.
        runs["created_at"] = pd.to_datetime(runs["created_at"], utc=True).dt.tz_convert(
            "Asia/Seoul"
        )
        # Historical failures may contain raw provider responses; never display them.
        failed = runs["status"].eq("failed") | runs["error_message"].notna()
        runs.loc[failed, "error_message"] = runs.loc[failed, "stage"].map(failure_message)
        return runs
