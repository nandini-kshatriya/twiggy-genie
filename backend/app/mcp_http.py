"""Streamable HTTP transport for /mcp with per-user bearer authentication."""

import json

from anyio import to_thread
from mcp.server.transport_security import TransportSecuritySettings
from starlette.types import ASGIApp, Receive, Scope, Send

from .db import session_scope
from .mcp_server import Caller, current_caller, mcp
from .security import resolve_bearer

# Builds the session manager; we route to it ourselves so /mcp and /mcp/ both work without redirects.
# DNS-rebinding checks are off because every request must carry a bearer token,
# which a rebinding page cannot obtain.
mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


async def _send_json(send: Send, status: int, body: dict, extra_headers: list[tuple[bytes, bytes]] = ()) -> None:
    payload = json.dumps(body).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(payload)).encode()), *extra_headers]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": payload})


def _bearer(scope: Scope) -> str | None:
    for key, value in scope.get("headers", []):
        if key == b"authorization":
            raw = value.decode("latin-1")
            if raw.lower().startswith("bearer "):
                return raw[7:].strip()
    return None


def _lookup(token: str) -> int | None:
    with session_scope() as s:
        return resolve_bearer(s, token)


class MCPEndpoint:
    def __init__(self, public_base_url: str) -> None:
        self.public_base_url = public_base_url.rstrip("/")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return
        if scope["method"] == "OPTIONS":
            await send({"type": "http.response.start", "status": 204, "headers": _cors_headers()})
            await send({"type": "http.response.body", "body": b""})
            return
        token = _bearer(scope)
        user_id = await to_thread.run_sync(_lookup, token) if token else None
        if user_id is None:
            await _send_json(
                send,
                401,
                {
                    "error": "unauthorized",
                    "message": "Send 'Authorization: Bearer <token>'. Get a token from POST /api/eval/token "
                    "or from Profile → Connect an AI assistant in the Twiggy web app.",
                },
                [(b"www-authenticate", b'Bearer realm="twiggy"'), *_cors_headers()],
            )
            return
        scope["twiggy_user_id"] = user_id
        scope.setdefault("state", {})["twiggy_user_id"] = user_id
        reset = current_caller.set(Caller(user_id=user_id))
        try:
            await mcp.session_manager.handle_request(scope, receive, _with_cors(send))
        finally:
            current_caller.reset(reset)


def _cors_headers() -> list[tuple[bytes, bytes]]:
    return [
        (b"access-control-allow-origin", b"*"),
        (b"access-control-allow-methods", b"GET, POST, DELETE, OPTIONS"),
        (
            b"access-control-allow-headers",
            b"authorization, content-type, mcp-session-id, mcp-protocol-version, last-event-id",
        ),
        (b"access-control-expose-headers", b"mcp-session-id, mcp-protocol-version"),
    ]


def _with_cors(send: Send) -> Send:
    async def wrapped(message):
        if message["type"] == "http.response.start":
            message = dict(message)
            message["headers"] = list(message.get("headers", [])) + _cors_headers()
        await send(message)

    return wrapped


def wrap_with_mcp(app: ASGIApp, public_base_url: str) -> ASGIApp:
    endpoint = MCPEndpoint(public_base_url)

    async def router(scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].rstrip("/") == "/mcp":
            await endpoint(scope, receive, send)
            return
        await app(scope, receive, send)

    return router
