#!/usr/bin/env bash
# Install a tiny login-session app used for macOS Local Network (TCC) permission.
# LaunchAgents cannot reach devices on your home network until this app has been opened once and
# Local Network has been allowed. The LaunchAgent plists associate themselves
# with this bundle id.
set -euo pipefail
APP_DIR="${HOME}/Applications/Noxhaven Home MCP.app"
CONTENTS="${APP_DIR}/Contents"
MACOS="${CONTENTS}/MacOS"
mkdir -p "$MACOS"

cat >"${CONTENTS}/Info.plist" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDevelopmentRegion</key>
  <string>en</string>
  <key>CFBundleExecutable</key>
  <string>Noxhaven Home MCP</string>
  <key>CFBundleIdentifier</key>
  <string>com.noxhaven.home-mcp</string>
  <key>CFBundleInfoDictionaryVersion</key>
  <string>6.0</string>
  <key>CFBundleName</key>
  <string>Noxhaven Home MCP</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0</string>
  <key>CFBundleVersion</key>
  <string>1</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>NSLocalNetworkUsageDescription</key>
  <string>Noxhaven Home MCP needs local network access so it can control your Dyson, Meaco and eufy devices on your home network.</string>
</dict>
</plist>
EOF

cat >"${MACOS}/Noxhaven Home MCP" <<'EOF'
#!/bin/bash
# Trigger a LAN socket so macOS can prompt for Local Network access, then exit.
/usr/bin/python3 - <<'PY'
import os, socket, subprocess
hosts = []
try:
    out = subprocess.run(["/sbin/route", "-n", "get", "default"], capture_output=True, text=True, timeout=3).stdout
    for line in out.splitlines():
        if line.strip().startswith("gateway:"):
            hosts.append((line.split(":", 1)[1].strip(), 80))
except Exception:
    pass
for var, port in (("DYSON_HOST", 1883), ("MEACO_HOST", 6668)):
    value = os.environ.get(var)
    if value:
        hosts.append((value, port))
for item in os.environ.get("HOME_MCP_PROBE", "").split():
    host, _, port = item.partition(":")
    hosts.append((host, int(port or 80)))
for host, port in hosts or [("192.0.2.1", 80)]:
    try:
        s = socket.create_connection((host, port), 2)
        s.close()
    except OSError:
        pass
PY
/usr/bin/osascript -e 'display dialog "Local network access is set up for Noxhaven Home MCP. If macOS asked for Local Network permission, click Allow, then the Dyson and Meaco controls will work from the background." buttons {"OK"} default button "OK" with title "Noxhaven Home MCP"' >/dev/null 2>&1 || true
EOF
chmod +x "${MACOS}/Noxhaven Home MCP"
echo "Installed ${APP_DIR}"
echo "Open it once (and click Allow if asked): open \"${APP_DIR}\""
