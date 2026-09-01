from ls_demo.config import Settings


def test_openrouter_key_gets_compatible_defaults(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-or-v1-test")
    monkeypatch.setenv("OPENAI_MODEL", "")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    settings = Settings.from_env()
    assert settings.openai_base_url == "https://openrouter.ai/api/v1"
    assert settings.openai_model == "openrouter/free"


def test_csv_mode_does_not_require_ls_keys():
    settings = Settings("", "", "openai-key")
    assert settings.missing_keys(include_ls=False) == []
    assert settings.missing_keys(include_ls=True) == ["LS_APP_KEY", "LS_APP_SECRET"]
