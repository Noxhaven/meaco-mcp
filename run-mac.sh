#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
mkdir -p logs
# shellcheck disable=SC1091
source "${ROOT}/load_env.sh"
load_dotenv_preserve .env
if [[ ! -d .venv ]]; then
  echo "Run ./mac-setup.sh first" >&2
  exit 1
fi
# shellcheck disable=SC1091
source .venv/bin/activate
exec meaco-mcp serve 2>&1 | tee -a "logs/meaco-mcp.log"