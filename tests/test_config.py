from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from wows_remote_agent.config import Settings, load_settings


def test_load_settings(config_path: Path) -> None:
    settings = load_settings(config_path)
    assert settings.listen.port == 8765
    assert settings.workflows["menu"].steps[0].target == "button"


def test_environment_token_override(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    token = "override-token-that-is-long-enough-for-testing"
    monkeypatch.setenv("WOWS_AGENT_TOKEN", token)
    assert load_settings(config_path).auth.token == token


def test_rejects_combat_key(config_data: dict) -> None:
    config_data["workflows"]["bad"] = {
        "description": "not allowed",
        "requires_confirmation": False,
        "steps": [{"action": "key", "key": "w"}],
    }
    with pytest.raises(ValidationError, match="non-menu key"):
        Settings.model_validate(config_data)


def test_rejects_unknown_configuration_field(tmp_path: Path, config_data: dict) -> None:
    config_data["arbitrary_shell"] = True
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(config_data), encoding="utf-8")
    with pytest.raises(ValidationError):
        load_settings(path)
