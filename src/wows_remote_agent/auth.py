from __future__ import annotations

import hmac
from collections.abc import Awaitable, Callable

from fastapi import Header, HTTPException, status
from starlette.types import ASGIApp, Message, Receive, Scope, Send


def is_valid_bearer(authorization: str | None, expected_token: str) -> bool:
    if not authorization:
        return False
    scheme, separator, token = authorization.partition(" ")
    return bool(
        separator
        and scheme.lower() == "bearer"
        and hmac.compare_digest(token.strip(), expected_token)
    )


def bearer_dependency(expected_token: str) -> Callable[..., Awaitable[None]]:
    async def require_bearer(authorization: str | None = Header(default=None)) -> None:
        if not is_valid_bearer(authorization, expected_token):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing or invalid bearer token",
                headers={"WWW-Authenticate": "Bearer"},
            )

    return require_bearer


class BearerAuthMiddleware:
    """Small ASGI middleware used to protect the mounted MCP application."""

    def __init__(self, app: ASGIApp, token: str) -> None:
        self.app = app
        self.token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {key.lower(): value for key, value in scope.get("headers", [])}
        raw_authorization = headers.get(b"authorization", b"").decode("latin-1")
        if is_valid_bearer(raw_authorization, self.token):
            await self.app(scope, receive, send)
            return

        async def send_unauthorized(message: Message) -> None:
            await send(message)

        await send_unauthorized(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b"Bearer"),
                ],
            }
        )
        await send_unauthorized(
            {"type": "http.response.body", "body": b'{"detail":"Unauthorized"}'}
        )
