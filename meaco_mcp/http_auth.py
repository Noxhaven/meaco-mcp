from __future__ import annotations

import hmac
import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


def required_mcp_token() -> str:
    token = (os.environ.get("MCP_AUTH_TOKEN") or "").strip()
    if not token:
        raise RuntimeError("MCP_AUTH_TOKEN must be set when serving HTTP")
    return token


class BearerTokenMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, token: str) -> None:
        cleaned = token.strip() if isinstance(token, str) else ""
        if not cleaned:
            raise ValueError("Bearer token must be a non-empty string")
        super().__init__(app)
        self._token = cleaned

    async def dispatch(self, request: Request, call_next) -> Response:
        header = request.headers.get("authorization", "")
        if not header.lower().startswith("bearer "):
            return JSONResponse({"error": "Missing Bearer token"}, status_code=401)
        provided = header[7:].strip()
        if not hmac.compare_digest(provided.encode("utf-8"), self._token.encode("utf-8")):
            return JSONResponse({"error": "Invalid token"}, status_code=401)
        return await call_next(request)
