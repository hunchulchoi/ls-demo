from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    ls_app_key: str
    ls_app_secret: str
    openai_api_key: str
    openai_model: str = "gpt-5-mini"
    openai_base_url: str = ""
    engine_entrypoint: str = ""
    database_path: str = "data/ls_demo.duckdb"
    runs_path: str = "runs"

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        api_key = os.getenv("OPENAI_API_KEY", "")
        base_url = os.getenv("OPENAI_BASE_URL", "")
        if not base_url and api_key.startswith("sk-or-v1-"):
            base_url = "https://openrouter.ai/api/v1"
        model = os.getenv("OPENAI_MODEL", "").strip()
        if not model:
            model = "openrouter/free" if "openrouter.ai" in base_url else "gpt-5-mini"
        return cls(
            ls_app_key=os.getenv("LS_APP_KEY", ""),
            ls_app_secret=os.getenv("LS_APP_SECRET", ""),
            openai_api_key=api_key,
            openai_model=model,
            openai_base_url=base_url,
            engine_entrypoint=os.getenv("ENGINE_ENTRYPOINT", ""),
        )

    def missing_keys(self, include_ls: bool = True) -> list[str]:
        values = {"OPENAI_API_KEY": self.openai_api_key}
        if include_ls:
            values |= {"LS_APP_KEY": self.ls_app_key, "LS_APP_SECRET": self.ls_app_secret}
        return [name for name, value in values.items() if not value]
