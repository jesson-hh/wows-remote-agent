from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from typing import Any

from .audit import AuditLogger
from .config import Settings
from .windows import (
    MENU_KEYS,
    click_at,
    find_game_process,
    focus_process,
    launch_executable,
    press_menu_key,
    release_menu_keys,
)


class Controller:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.audit = AuditLogger(settings.audit_log)
        self._operation_lock = threading.Lock()
        self._abort = threading.Event()
        self._active_workflow: str | None = None
        self._started_at = datetime.now(UTC)

    def status(self) -> dict[str, Any]:
        process = find_game_process(self.settings.game.process_names)
        return {
            "service": "wows-remote-agent",
            "version": "0.1.0",
            "started_at": self._started_at.isoformat(),
            "game_running": process is not None,
            "game_pid": process.pid if process else None,
            "active_workflow": self._active_workflow,
            "abort_requested": self._abort.is_set(),
            "configured_workflows": sorted(self.settings.workflows),
            "configured_targets": sorted(self.settings.targets),
            "direct_actions_enabled": self.settings.safety.allow_direct_actions,
            "emergency_stop": "Ctrl+Alt+F12",
        }

    def workflow_summary(self) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for name, workflow in self.settings.workflows.items():
            required_targets = sorted(
                {
                    step.target
                    for step in workflow.steps
                    if step.action == "click" and step.target is not None
                }
            )
            missing_targets = [
                name for name in required_targets if name not in self.settings.targets
            ]
            result[name] = {
                "description": workflow.description,
                "requires_confirmation": workflow.requires_confirmation,
                "ready": not missing_targets,
                "missing_targets": missing_targets,
                "step_count": len(workflow.steps),
            }
        return result

    def _record(self, event: str, function: Any, **details: Any) -> Any:
        try:
            result = function()
        except Exception as exc:
            self.audit.write(event, ok=False, details={**details, "error": str(exc)})
            raise
        self.audit.write(event, ok=True, details=details)
        return result

    def launch_game(self) -> dict[str, Any]:
        existing = find_game_process(self.settings.game.process_names)
        if existing:
            return {"launched": False, "already_running": True, "pid": existing.pid}

        def launch() -> int:
            return launch_executable(
                self.settings.game.executable,
                self.settings.game.arguments,
            )

        pid = self._record("launch_game", launch)
        return {"launched": True, "already_running": False, "pid": pid}

    def focus_game(self) -> dict[str, Any]:
        process = find_game_process(self.settings.game.process_names)
        if not process:
            raise RuntimeError("The configured game process is not running")
        return self._record(
            "focus_game",
            lambda: focus_process(process.pid, self.settings.game.window_title_contains),
            pid=process.pid,
        )

    def wait_for_game(self, timeout_ms: int) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_ms / 1000
        last_error = "The configured game process is not running"
        while time.monotonic() < deadline:
            if self._abort.is_set():
                raise RuntimeError("Workflow aborted")
            process = find_game_process(self.settings.game.process_names)
            if process:
                try:
                    window = focus_process(
                        process.pid,
                        self.settings.game.window_title_contains,
                    )
                except RuntimeError as exc:
                    last_error = str(exc)
                else:
                    self.audit.write(
                        "wait_for_game",
                        ok=True,
                        details={"pid": process.pid, "timeout_ms": timeout_ms},
                    )
                    return {"pid": process.pid, **window}
            if self._abort.wait(0.5):
                raise RuntimeError("Workflow aborted")
        self.audit.write(
            "wait_for_game",
            ok=False,
            details={"timeout_ms": timeout_ms, "error": last_error},
        )
        raise TimeoutError(f"Game window did not become ready: {last_error}")

    def click_target(self, target_name: str, *, from_workflow: bool = False) -> dict[str, Any]:
        if not from_workflow and not self.settings.safety.allow_direct_actions:
            raise PermissionError("Direct actions are disabled; use a configured workflow")
        target = self.settings.targets.get(target_name)
        if target is None:
            raise KeyError(f"Target is not calibrated: {target_name}")
        self._record(
            "click_target",
            lambda: click_at(target.x, target.y),
            target=target_name,
            x=target.x,
            y=target.y,
        )
        return {"clicked": target_name, "x": target.x, "y": target.y}

    def keypress(self, key: str, *, from_workflow: bool = False) -> dict[str, str]:
        normalized = key.casefold()
        if normalized not in MENU_KEYS:
            raise ValueError("Only short menu-navigation keys are allowed")
        if not from_workflow and not self.settings.safety.allow_direct_actions:
            raise PermissionError("Direct actions are disabled; use a configured workflow")
        self._record("press_menu_key", lambda: press_menu_key(normalized), key=normalized)
        return {"pressed": normalized}

    def run_workflow(self, name: str, *, confirmed: bool = False) -> dict[str, Any]:
        workflow = self.settings.workflows.get(name)
        if workflow is None:
            raise KeyError(f"Unknown workflow: {name}")
        if workflow.requires_confirmation and not confirmed:
            raise PermissionError(f"Workflow {name!r} requires explicit user confirmation")
        if not self._operation_lock.acquire(blocking=False):
            raise RuntimeError(f"Another operation is already active: {self._active_workflow}")

        self._abort.clear()
        self._active_workflow = name
        started = time.monotonic()
        completed = 0
        self.audit.write(
            "workflow_started",
            ok=True,
            details={"workflow": name, "confirmed": confirmed},
        )
        try:
            for index, step in enumerate(workflow.steps):
                if self._abort.is_set():
                    raise RuntimeError("Workflow aborted")
                if time.monotonic() - started > self.settings.safety.max_workflow_seconds:
                    raise TimeoutError("Workflow exceeded max_workflow_seconds")

                if step.action == "launch":
                    self.launch_game()
                elif step.action == "focus":
                    self.focus_game()
                elif step.action == "wait_for_game":
                    self.wait_for_game(step.ms or 0)
                elif step.action == "click":
                    self.click_target(step.target or "", from_workflow=True)
                elif step.action == "key":
                    self.keypress(step.key or "", from_workflow=True)
                elif step.action == "wait":
                    wait_seconds = (step.ms or 0) / 1000
                    if self._abort.wait(wait_seconds):
                        raise RuntimeError("Workflow aborted")
                else:  # pragma: no cover - protected by configuration validation
                    raise RuntimeError(f"Unsupported workflow action: {step.action}")
                completed = index + 1
        except Exception as exc:
            self.audit.write(
                "workflow_finished",
                ok=False,
                details={"workflow": name, "completed_steps": completed, "error": str(exc)},
            )
            raise
        finally:
            self._active_workflow = None
            self._operation_lock.release()

        elapsed_ms = round((time.monotonic() - started) * 1000)
        self.audit.write(
            "workflow_finished",
            ok=True,
            details={"workflow": name, "completed_steps": completed, "elapsed_ms": elapsed_ms},
        )
        return {"workflow": name, "completed_steps": completed, "elapsed_ms": elapsed_ms}

    def abort(self, *, source: str = "remote") -> dict[str, Any]:
        self._abort.set()
        release_menu_keys()
        self.audit.write("abort", ok=True, details={"source": source})
        return {"aborted": True, "source": source, "released_keys": sorted(MENU_KEYS)}
