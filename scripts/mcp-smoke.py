from __future__ import annotations

import argparse
import asyncio
import getpass
import os

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


async def check(url: str, token: str, *, capture_screen: bool = False) -> None:
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        follow_redirects=True,
    ) as http_client:
        transport = streamable_http_client(url, http_client=http_client)
        async with Client(transport) as client:
            tools = await client.list_tools()
            names = sorted(tool.name for tool in tools.tools)
            required = {"get_status", "list_workflows", "abort"}
            missing = required.difference(names)
            if missing:
                raise RuntimeError(f"Missing MCP tools: {sorted(missing)}")
            status_result = await client.call_tool("get_status")
            if status_result.is_error:
                raise RuntimeError("get_status returned an MCP tool error")
            print("MCP handshake OK")
            print("Tools:", ", ".join(names))
            if capture_screen:
                screenshot_result = await client.call_tool("capture_screen")
                if screenshot_result.is_error:
                    raise RuntimeError("capture_screen returned an MCP tool error")
                content_types = [block.type for block in screenshot_result.content]
                if "image" not in content_types:
                    raise RuntimeError(f"Screenshot did not return image content: {content_types}")
                print("Screenshot image content OK")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify an MCP connection and list tools")
    parser.add_argument("--url", required=True)
    parser.add_argument("--token-env", default="WOWS_REMOTE_AGENT_TOKEN")
    parser.add_argument("--capture-screen", action="store_true")
    args = parser.parse_args()
    token = os.environ.get(args.token_env) or getpass.getpass("Bearer token: ")
    if len(token) < 32:
        raise SystemExit("Bearer token is missing or too short")
    asyncio.run(check(args.url, token, capture_screen=args.capture_screen))


if __name__ == "__main__":
    main()
