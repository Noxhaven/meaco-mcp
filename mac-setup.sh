#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
PYTHON=""
if [[ -x /opt/homebrew/bin/python3.12 ]]; then
  PYTHON="/opt/homebrew/bin/python3.12"
else
  for candidate in python3.12 python3.11 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
      ver="$($candidate -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')"
      major="${ver%%.*}"
      minor="${ver#*.}"
      if [[ "$major" -ge 3 && "$minor" -ge 11 ]]; then
        PYTHON="$candidate"
        break
      fi
    fi
  done
fi
if [[ -z "$PYTHON" ]]; then
  if command -v brew >/dev/null 2>&1; then
    brew install python@3.12 || brew install python@3.11
    if [[ -x /opt/homebrew/bin/python3.12 ]]; then
      PYTHON="/opt/homebrew/bin/python3.12"
    else
      for candidate in "$(brew --prefix python@3.12 2>/dev/null)/bin/python3" \
        "$(brew --prefix python@3.11 2>/dev/null)/bin/python3"; do
        if [[ -x "$candidate" ]]; then
          PYTHON="$candidate"
          break
        fi
      done
    fi
  fi
fi
if [[ -z "$PYTHON" ]]; then
  echo "Python 3.11+ is required (install via Homebrew: brew install python@3.12)" >&2
  exit 1
fi
"$PYTHON" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
mkdir -p logs
PLIST="${HOME}/Library/LaunchAgents/com.noxhaven.meaco-mcp.plist"
cat >"$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.noxhaven.meaco-mcp</string>
  <key>ProgramArguments</key>
  <array>
    <string>${ROOT}/run-mac.sh</string>
  </array>
  <key>WorkingDirectory</key>
  <string>${ROOT}</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>LimitLoadToSessionType</key>
  <string>Aqua</string>
  <key>AssociatedBundleIdentifiers</key>
  <array>
    <string>com.noxhaven.home-mcp</string>
  </array>
  <key>StandardOutPath</key>
  <string>${ROOT}/logs/launchd.out.log</string>
  <key>StandardErrorPath</key>
  <string>${ROOT}/logs/launchd.err.log</string>
</dict>
</plist>
EOF
echo "Venv ready. LaunchAgent written to $PLIST"
echo "Load with: launchctl load -w \"$PLIST\""
if [[ -x "${ROOT}/macos/install-local-network-app.sh" ]]; then
  "${ROOT}/macos/install-local-network-app.sh" || true
fi
