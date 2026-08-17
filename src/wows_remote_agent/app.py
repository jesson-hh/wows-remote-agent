from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Response
from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from pydantic import BaseModel, ConfigDict

from . import __version__
from .auth import BearerAuthMiddleware, bearer_dependency
from .capture import capture_jpeg
from .config import load_settings
from .controller import Controller
from .hotkey import EmergencyStopMonitor


class StrictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WorkflowRequest(StrictRequest):
    confirmed: bool = False


class TargetRequest(StrictRequest):
    target: str


class KeyRequest(StrictRequest):
    key: str


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=403, detail=str(exc))
    if isinstance(exc, (KeyError, ValueError, FileNotFoundError)):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, TimeoutError):
        return HTTPException(status_code=408, detail=str(exc))
    return HTTPException(status_code=409, detail=str(exc))


def build_app(config_path: str | Path | None = None) -> FastAPI:
    settings = load_settings(config_path)
    controller = Controller(settings)
    monitor = EmergencyStopMonitor(controller)
    mcp = MCPServer(
        "WoWS Remote Agent",
        instructions=(
            "Menu-only remote control for a Windows gaming PC. Prefer get_status and "
            "list_workflows before mutations. Run only workflows explicitly requested by the "
            "user. Never claim autonomous battle play. start_battle requires confirmed=true. "
            "Use abort immediately if the UI differs from the expected state."
        ),
    )

    @mcp.tool()
    def get_status() -> dict[str, Any]:
        """Read service and game status without changing the computer."""
        return controller.status()

    @mcp.tool()
    def list_workflows() -> dict[str, Any]:
        """List configured workflows, readiness, and confirmation requirements."""
        return controller.workflow_summary()

    @mcp.tool()
    def capture_screen() -> Image:
        """Capture the interactive Windows desktop as a resized JPEG encoded with base64."""
        return Image(data=capture_jpeg(), format="jpeg")

    @mcp.tool()
    def launch_game() -> dict[str, Any]:
        """Launch only the exact executable configured locally by the owner."""
        return controller.launch_game()

    @mcp.tool()
    def focus_game() -> dict[str, Any]:
        """Bring the configured World of Warships window to the foreground."""
        return controller.focus_game()

    @mcp.tool()
    def run_workflow(name: str, confirmed: bool = False) -> dict[str, Any]:
        """Run one locally configured menu workflow; confirmation-gated workflows need true."""
        return controller.run_workflow(name, confirmed=confirmed)

    @mcp.tool()
    def click_target(target: str) -> dict[str, Any]:
        """Click a calibrated target only when direct actions are enabled locally."""
        return controller.click_target(target)

    @mcp.tool()
    def press_menu_key(key: str) -> dict[str, str]:
        """Tap a menu-navigation key only when direct actions are enabled locally."""
        return controller.keypress(key)

    @mcp.tool(name="abort")
    def abort_tool() -> dict[str, Any]:
        """Stop the current workflow and release every allowed menu key."""
        return controller.abort(source="mcp")

    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        host=settings.listen.host,
    )

    @contextlib.asynccontextmanager
    async def lifespan(_app: FastAPI):
        monitor.start()
        async with mcp.session_manager.run():
            yield
        monitor.stop()
        controller.abort(source="shutdown")

    app = FastAPI(
        title="WoWS Remote Agent",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.controller = controller
    app.state.settings = settings
    app.state.mcp = mcp
    require_bearer = bearer_dependency(settings.auth.token)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "wows-remote-agent", "version": __version__}

    @app.get("/v1/status", dependencies=[Depends(require_bearer)])
    async def status() -> dict[str, Any]:
        return controller.status()

    @app.get("/v1/workflows", dependencies=[Depends(require_bearer)])
    async def workflows() -> dict[str, Any]:
        return controller.workflow_summary()

    @app.get("/v1/screenshot", dependencies=[Depends(require_bearer)])
    def screenshot() -> Response:
        try:
            payload = capture_jpeg()
        except Exception as exc:
            raise _http_error(exc) from exc
        return Response(content=payload, media_type="image/jpeg")

    @app.post("/v1/launch", dependencies=[Depends(require_bearer)])
    def launch() -> dict[str, Any]:
        try:
            return controller.launch_game()
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/v1/focus", dependencies=[Depends(require_bearer)])
    def focus() -> dict[str, Any]:
        try:
            return controller.focus_game()
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/v1/workflows/{name}", dependencies=[Depends(require_bearer)])
    def workflow(name: str, request: WorkflowRequest) -> dict[str, Any]:
        try:
            return controller.run_workflow(name, confirmed=request.confirmed)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/v1/click", dependencies=[Depends(require_bearer)])
    def click(request: TargetRequest) -> dict[str, Any]:
        try:
            return controller.click_target(request.target)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/v1/key", dependencies=[Depends(require_bearer)])
    def keypress(request: KeyRequest) -> dict[str, str]:
        try:
            return controller.keypress(request.key)
        except Exception as exc:
            raise _http_error(exc) from exc

    @app.post("/v1/abort", dependencies=[Depends(require_bearer)])
    def abort() -> dict[str, Any]:
        return controller.abort(source="rest")

    app.mount("/mcp", BearerAuthMiddleware(mcp_app, settings.auth.token))
    return app
