from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ListenConfig(StrictModel):
    host: str = "0.0.0.0"
    port: int = Field(default=8765, ge=1024, le=65535)


class AuthConfig(StrictModel):
    token: str = Field(min_length=32)


class GameConfig(StrictModel):
    executable: str = ""
    arguments: list[str] = Field(default_factory=list)
    process_names: list[str] = Field(
        default_factory=lambda: ["WorldOfWarships64.exe", "WorldOfWarships.exe"]
    )
    window_title_contains: list[str] = Field(
        default_factory=lambda: ["World of Warships", "战舰世界"]
    )


class SafetyConfig(StrictModel):
    allow_direct_actions: bool = False
    max_workflow_steps: int = Field(default=30, ge=1, le=100)
    max_wait_ms: int = Field(default=15_000, ge=100, le=60_000)
    max_workflow_seconds: int = Field(default=120, ge=5, le=600)


class Target(StrictModel):
    x: int = Field(ge=-16_384, le=16_384)
    y: int = Field(ge=-16_384, le=16_384)


class WorkflowStep(StrictModel):
    action: Literal["launch", "focus", "wait_for_game", "click", "key", "wait"]
    target: str | None = None
    key: str | None = None
    ms: int | None = None

    @model_validator(mode="after")
    def validate_arguments(self) -> WorkflowStep:
        if self.action == "click" and not self.target:
            raise ValueError("click steps require target")
        if self.action == "key" and not self.key:
            raise ValueError("key steps require key")
        if self.action in {"wait", "wait_for_game"} and self.ms is None:
            raise ValueError(f"{self.action} steps require ms")
        return self


class Workflow(StrictModel):
    description: str = ""
    requires_confirmation: bool = False
    steps: list[WorkflowStep] = Field(min_length=1)


class Settings(StrictModel):
    listen: ListenConfig = Field(default_factory=ListenConfig)
    auth: AuthConfig
    game: GameConfig = Field(default_factory=GameConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    targets: dict[str, Target] = Field(default_factory=dict)
    workflows: dict[str, Workflow] = Field(default_factory=dict)
    audit_log: str = ""

    @model_validator(mode="after")
    def validate_workflows(self) -> Settings:
        allowed_keys = {
            "enter",
            "escape",
            "tab",
            "space",
            "up",
            "down",
            "left",
            "right",
            "home",
            "end",
            "pageup",
            "pagedown",
        }
        for name, workflow in self.workflows.items():
            if len(workflow.steps) > self.safety.max_workflow_steps:
                raise ValueError(f"workflow {name!r} exceeds max_workflow_steps")
            for step in workflow.steps:
                if step.action == "wait" and (step.ms or 0) > self.safety.max_wait_ms:
                    raise ValueError(f"workflow {name!r} has an excessive wait")
                if (
                    step.action == "wait_for_game"
                    and (step.ms or 0) > self.safety.max_workflow_seconds * 1000
                ):
                    raise ValueError(f"workflow {name!r} has an excessive wait_for_game")
                if step.action == "key" and (step.key or "").lower() not in allowed_keys:
                    raise ValueError(f"workflow {name!r} uses a non-menu key")
        return self


def default_config_path() -> Path:
    override = os.environ.get("WOWS_AGENT_CONFIG")
    if override:
        return Path(override).expanduser()
    program_data = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
    return Path(program_data) / "WoWSRemoteAgent" / "config.json"


def load_settings(path: str | Path | None = None) -> Settings:
    config_path = Path(path) if path else default_config_path()
    with config_path.open("r", encoding="utf-8-sig") as handle:
        data = json.load(handle)

    token_override = os.environ.get("WOWS_AGENT_TOKEN")
    if token_override:
        data.setdefault("auth", {})["token"] = token_override

    settings = Settings.model_validate(data)
    if not settings.audit_log:
        settings.audit_log = str(config_path.parent / "logs" / "audit.jsonl")
    return settings
