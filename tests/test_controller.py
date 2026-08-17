from __future__ import annotations

from pathlib import Path

import pytest

import wows_remote_agent.controller as controller_module
from wows_remote_agent.config import load_settings
from wows_remote_agent.controller import Controller


def test_workflow_runs_calibrated_click(config_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clicked: list[tuple[int, int]] = []
    monkeypatch.setattr(controller_module, "click_at", lambda x, y: clicked.append((x, y)))
    controller = Controller(load_settings(config_path))

    result = controller.run_workflow("menu")

    assert result["completed_steps"] == 1
    assert clicked == [(100, 200)]


def test_confirmation_gate(config_path: Path) -> None:
    controller = Controller(load_settings(config_path))
    with pytest.raises(PermissionError, match="explicit user confirmation"):
        controller.run_workflow("confirmed")
    assert controller.run_workflow("confirmed", confirmed=True)["completed_steps"] == 1


def test_direct_actions_disabled(config_path: Path) -> None:
    controller = Controller(load_settings(config_path))
    with pytest.raises(PermissionError, match="Direct actions are disabled"):
        controller.click_target("button")


def test_workflow_reports_missing_target(config_path: Path) -> None:
    controller = Controller(load_settings(config_path))
    del controller.settings.targets["button"]
    summary = controller.workflow_summary()
    assert summary["menu"]["ready"] is False
    assert summary["menu"]["missing_targets"] == ["button"]
