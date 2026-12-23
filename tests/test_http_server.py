import pytest
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

from meaco_mcp.http_auth import BearerTokenMiddleware, required_mcp_token


async def _ok(_request: Request) -> JSONResponse:
    return JSONResponse({"ok": True})


@pytest.mark.asyncio
async def test_bearer_rejects_missing_and_invalid_tokens() -> None:
    app = Starlette(routes=[Route("/", _ok)])
    app.add_middleware(BearerTokenMiddleware, token="secret")
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://127.0.0.1"
    ) as c:
        assert (await c.get("/")).status_code == 401
        assert (await c.get("/", headers={"authorization": "Basic abc"})).status_code == 401
        assert (await c.get("/", headers={"authorization": "Bearer wrong"})).status_code == 401
        assert (await c.get("/", headers={"authorization": "Bearer secret"})).status_code == 200


@pytest.mark.parametrize("bad_token", ["", "   "])
def test_bearer_middleware_rejects_empty_token(bad_token: str) -> None:
    app = Starlette(routes=[Route("/", _ok)])
    with pytest.raises(ValueError, match="non-empty"):
        BearerTokenMiddleware(app, token=bad_token)


@pytest.mark.parametrize("bad_env", [None, "", "   "])
def test_required_mcp_token_rejects_blank_env(
    monkeypatch: pytest.MonkeyPatch, bad_env: str | None
) -> None:
    if bad_env is None:
        monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    else:
        monkeypatch.setenv("MCP_AUTH_TOKEN", bad_env)
    with pytest.raises(RuntimeError, match="MCP_AUTH_TOKEN"):
        required_mcp_token()


def test_required_mcp_token_trims_valid_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MCP_AUTH_TOKEN", "  my-secret  ")
    assert required_mcp_token() == "my-secret"


async def _asgi_get(app: Starlette, authorization: str | None) -> int:
    headers: list[tuple[bytes, bytes]] = []
    if authorization is not None:
        headers.append((b"authorization", authorization.encode("latin-1")))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": headers,
        "client": ("127.0.0.1", 123),
        "server": ("127.0.0.1", 80),
    }
    status_code = 0

    async def receive() -> dict[str, object]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, object]) -> None:
        nonlocal status_code
        if message["type"] == "http.response.start":
            status = message["status"]
            assert isinstance(status, int)
            status_code = status

    await app(scope, receive, send)
    return status_code


@pytest.mark.asyncio
async def test_bearer_accepts_non_ascii_token() -> None:
    token = "sécret"
    app = Starlette(routes=[Route("/", _ok)])
    app.add_middleware(BearerTokenMiddleware, token=token)
    assert await _asgi_get(app, f"Bearer {token}") == 200
    assert await _asgi_get(app, "Bearer wrong") == 401


@pytest.mark.asyncio
async def test_tools_list(monkeypatch):
    monkeypatch.setenv("MCP_AUTH_TOKEN", "t")
    from meaco_mcp.server import mcp

    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        host="0.0.0.0",
    )
    app.add_middleware(BearerTokenMiddleware, token="t")
    headers = {
        "authorization": "Bearer t",
        "accept": "application/json",
        "content-type": "application/json",
    }
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1") as c:
            await c.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "t", "version": "1"},
                    },
                },
            )
            r = await c.post(
                "/mcp",
                headers=headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            names = {t["name"] for t in r.json()["result"]["tools"]}
            assert "get_status" in names
            assert "set_mode" in names
            assert "set_target_humidity" in names