# meaco-mcp

MCP server to control a **Meaco Arete Two 20L** dehumidifier locally over Tuya LAN (**tinytuya**). Product id `enfzbqosid8fyyrs`, category `cs`. Matches the DPS map from [tuya-local `meaco_aretetwo_dehumidifier.yaml`](https://github.com/make-all/tuya-local/blob/main/custom_components/tuya_local/devices/meaco_aretetwo_dehumidifier.yaml).

There is **no cloud control fallback** — commands go to the device on your LAN only.

## Requirements

- Python **3.11+**
- Dehumidifier paired in **Smart Life** or **Tuya Smart**
- Same LAN as this server
- `MCP_AUTH_TOKEN` for HTTP mode

## Tuya / tinytuya setup

1. Re-pair the Meaco in Smart Life or Tuya Smart if needed.
2. Create a **Tuya IoT** project in the **EU** data centre at [iot.tuya.com](https://iot.tuya.com).
3. Link your Smart Life / Tuya app account to the project.
4. On your Mac (same home network as the Meaco), run the tinytuya wizard and save `devices.json`:

   ```bash
   python -m tinytuya wizard
   ```

5. Restrict the file: `chmod 600 devices.json`

6. In `.env`, set `MEACO_DEVICES_FILE` to that path (or copy entries into env vars).

Optional overrides: `MEACO_HOST`, `MEACO_DEVICE_ID`, `MEACO_LOCAL_KEY`, `MEACO_VERSION` (else tries **3.5 → 3.4 → 3.3**).

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
cp .env.example .env   # set MCP_AUTH_TOKEN and MEACO_DEVICES_FILE
```

### macOS (Homebrew + LaunchAgent)

```bash
chmod +x mac-setup.sh call.sh run-mac.sh run.sh
./mac-setup.sh
# launchctl load -w ~/Library/LaunchAgents/com.noxhaven.meaco-mcp.plist
```

On macOS Sequoia and later, a LaunchAgent cannot talk to devices on your Wi-Fi until you grant **Local Network** permission. `mac-setup.sh` installs **Noxhaven Home MCP.app** in `~/Applications`. Open it once and click **Allow** if macOS asks, then reload the LaunchAgent:

```bash
open "$HOME/Applications/Noxhaven Home MCP.app"
launchctl kickstart -k "gui/$(id -u)/com.noxhaven.meaco-mcp"
```



Uses Homebrew `python3.12` at `/opt/homebrew/bin/python3.12` when present.

## Run

```bash
export MCP_AUTH_TOKEN='long-random-secret'
./run.sh
```

| Variable | Default |
|----------|---------|
| `MCP_HOST` | `127.0.0.1` |
| `MCP_PORT` | `8002` |
| `MCP_HTTP_PATH` | `/mcp` |

MCP URL: `http://HOST:PORT/mcp` with `Authorization: Bearer YOUR_TOKEN`.

Stdio: `meaco-mcp serve --transport stdio`

CLI without MCP:

```bash
meaco-mcp scan
meaco-mcp status
```

### Quick tool call

```bash
./call.sh --list
./call.sh get_status
./call.sh set_power '{"on": true}'
./call.sh set_target_humidity '{"percent": 50}'
```

## MCP tools

| Tool | Arguments |
|------|-----------|
| `get_status` | _(none)_ |
| `set_power` | `on` (bool) |
| `set_mode` | `mode`: `smart_humidity` \| `laundry` \| `night` \| `purify` |
| `set_target_humidity` | `percent` (int 35–70, step 5) |
| `set_child_lock` | `on` (bool) |
| `set_off_timer` | `hours` (0–24, 0 = cancel) |
| `set_on_timer` | `hours` (0–24, 0 = cancel) |

`get_status` returns power, friendly mode name, target/current humidity %, child lock, off/on timers, decoded fault bitmap (including `tank_full`).

This device has **no** fan speed, temperature, PM2.5, filter, or ioniser DPs.

## Tests

```bash
pytest
```

## License

MIT