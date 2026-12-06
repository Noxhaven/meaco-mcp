#!/usr/bin/env bash
# MCP tools/call helper (bash 3.2 compatible — macOS default)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
# shellcheck disable=SC1091
source "${ROOT}/load_env.sh"
load_dotenv_preserve .env
HOST="${MCP_HOST:-127.0.0.1}"
PORT="${MCP_PORT:-8002}"
PATH_MCP="${MCP_HTTP_PATH:-/mcp}"
URL="http://${HOST}:${PORT}${PATH_MCP}"
TOKEN="${MCP_AUTH_TOKEN:?Set MCP_AUTH_TOKEN in .env}"
AUTH_HEADER="Authorization: Bearer ${TOKEN}"
ACCEPT_HEADER="Accept: application/json"
CTYPE_HEADER="Content-Type: application/json"

mcp_post() {
  local body="$1"
  curl -sS -X POST "$URL" \
    -H "$AUTH_HEADER" \
    -H "$ACCEPT_HEADER" \
    -H "$CTYPE_HEADER" \
    -d "$body"
}

mcp_initialize() {
  mcp_post '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"call.sh","version":"1"}}}' >/dev/null
}

if [[ "${1:-}" == "--list" ]]; then
  mcp_initialize
  mcp_post '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}' | python3 -c '
import json, sys
data = json.load(sys.stdin)
for t in data.get("result", {}).get("tools", []):
    print(t["name"])
    print(json.dumps(t.get("inputSchema") or {}, indent=2, sort_keys=True))
    print("---")
'
  exit 0
fi

TOOL="${1:?Usage: call.sh [--list] | call.sh <tool> [json-args]}"
RAW_ARGS="${2:-}"
PAYLOAD="$(python3 - "$TOOL" "$RAW_ARGS" <<'PY'
import json, sys

tool, raw_args = sys.argv[1], sys.argv[2]
if raw_args == "":
    args = {}
else:
    try:
        args = json.loads(raw_args)
    except json.JSONDecodeError as exc:
        sys.exit(f"Invalid JSON arguments: {exc}")
    if not isinstance(args, dict):
        sys.exit("JSON arguments must be an object, e.g. '{\"on\": true}'")

print(
    json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }
    )
)
PY
)"
mcp_initialize
mcp_post "$PAYLOAD"
echo
