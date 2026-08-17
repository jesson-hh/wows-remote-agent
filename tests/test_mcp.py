from __future__ import annotations

import asyncio
from pathlib import Path

from mcp import Client

from wows_remote_agent.app import build_app


def test_mcp_tools_are_registered(config_path: Path) -> None:
    app = build_app(config_path)

    async def list_names() -> set[str]:
        async with Client(app.state.mcp) as client:
            result = await client.list_tools()
            return {tool.name for tool in result.tools}

    names = asyncio.run(list_names())
    assert {
        "get_status",
        "list_workflows",
        "capture_screen",
        "run_workflow",
        "abort",
    }.issubset(names)
