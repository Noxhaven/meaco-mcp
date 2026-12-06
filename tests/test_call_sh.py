from __future__ import annotations

import json
import os
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Self

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
CALL_SH = REPO_ROOT / "call.sh"


class _RecordingMCPServer:
    def __init__(self, expected_token: str = "test-token") -> None:
        self.expected_token = expected_token
        self.requests: list[dict[str, Any]] = []
        self.invalid_bodies: list[str] = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *_args: Any) -> None:
                pass

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                if self.headers.get("Authorization") != f"Bearer {outer.expected_token}":
                    self.send_response(401)
                    self.end_headers()
                    return
                try:
                    body = json.loads(raw)
                except json.JSONDecodeError:
                    outer.invalid_bodies.append(raw)
                    self.send_response(400)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"error":"invalid json"}')
                    return
                outer.requests.append(body)
                if body.get("method") == "tools/list":
                    resp: dict[str, Any] = {
                        "jsonrpc": "2.0",
                        "id": body.get("id"),
                        "result": {"tools": [{"name": "get_status", "inputSchema": {}}]},
                    }
                else:
                    resp = {"jsonrpc": "2.0", "id": body.get("id"), "result": {"ok": True}}
                encoded = json.dumps(resp).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(
            target=self._httpd.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )

    def __enter__(self) -> Self:
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2)


def _run_call_sh(port: int, *args: str) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "MCP_HOST": "127.0.0.1",
        "MCP_PORT": str(port),
        "MCP_HTTP_PATH": "/mcp",
        "MCP_AUTH_TOKEN": "test-token",
    }
    return subprocess.run(
        ["bash", str(CALL_SH), *args],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("cli_args", "expected_name", "expected_arguments"),
    [
        (("get_status",), "get_status", {}),
        (("get_status", "{}"), "get_status", {}),
        (("set_power", '{"on": false}'), "set_power", {"on": False}),
        (('weird"tool', "{}"), 'weird"tool', {}),
    ],
)
def test_call_sh_sends_valid_json_rpc(
    cli_args: tuple[str, ...],
    expected_name: str,
    expected_arguments: dict[str, Any],
) -> None:
    with _RecordingMCPServer() as srv:
        proc = _run_call_sh(srv.port, *cli_args)
    assert proc.returncode == 0, proc.stderr
    assert srv.invalid_bodies == []
    assert len(srv.requests) == 2
    assert srv.requests[0]["method"] == "initialize"
    call_req = srv.requests[1]
    assert call_req["method"] == "tools/call"
    assert call_req["params"] == {"name": expected_name, "arguments": expected_arguments}


@pytest.mark.parametrize("bad_args", ["{invalid", "[]", "123", '"hello"'])
def test_call_sh_rejects_invalid_json_arguments_before_posting(bad_args: str) -> None:
    with _RecordingMCPServer() as srv:
        proc = _run_call_sh(srv.port, "set_power", bad_args)
    assert proc.returncode != 0
    assert srv.requests == []
    assert srv.invalid_bodies == []


def test_call_sh_list_tools() -> None:
    with _RecordingMCPServer() as srv:
        proc = _run_call_sh(srv.port, "--list")
    assert proc.returncode == 0, proc.stderr
    assert "get_status" in proc.stdout
    assert [r["method"] for r in srv.requests] == ["initialize", "tools/list"]
