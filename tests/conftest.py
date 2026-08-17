from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def config_data(tmp_path: Path) -> dict:
    return {
        "listen": {"host": "127.0.0.1", "port": 8765},
        "auth": {"token": "test-token-that-is-definitely-longer-than-32-chars"},
        "game": {
            "executable": "",
            "arguments": [],
            "process_names": ["definitely-not-a-real-process.exe"],
            "window_title_contains": ["World of Warships"],
        },
        "safety": {
            "allow_direct_actions": False,
            "max_workflow_steps": 30,
            "max_wait_ms": 15000,
            "max_workflow_seconds": 120,
        },
        "targets": {
            "button": {"x": 100, "y": 200},
        },
        "workflows": {
            "menu": {
                "description": "test workflow",
                "requires_confirmation": False,
                "steps": [{"action": "click", "target": "button"}],
            },
            "confirmed": {
                "description": "confirmation test",
                "requires_confirmation": True,
                "steps": [{"action": "wait", "ms": 1}],
            },
        },
        "audit_log": str(tmp_path / "audit.jsonl"),
    }


@pytest.fixture
def config_path(tmp_path: Path, config_data: dict) -> Path:
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config_data), encoding="utf-8")
    return path
