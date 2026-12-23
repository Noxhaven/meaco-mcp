from __future__ import annotations

from typing import Any

from meaco_mcp.dps import (
    DPS_CHILD_LOCK,
    DPS_CURRENT_HUMIDITY,
    DPS_FAULT,
    DPS_MODE,
    DPS_OFF_TIMER,
    DPS_OFF_TIMER_LEFT,
    DPS_ON_TIMER,
    DPS_POWER,
    DPS_TARGET_HUMIDITY,
    MODE_FRIENDLY,
    active_fault_names,
    dps_mode_to_tool,
    decode_faults,
    normalize_timer_read,
)


def _dps_dict(raw: dict[str, Any]) -> dict[str, Any]:
    inner = raw.get("dps")
    if isinstance(inner, dict):
        return {str(k): v for k, v in inner.items()}
    if "dps" not in raw and raw:
        return {str(k): v for k, v in raw.items() if k != "Err"}
    return {}


def map_status(payload: dict[str, Any]) -> dict[str, Any]:
    dps = _dps_dict(payload)
    mode_key = dps_mode_to_tool(dps.get(DPS_MODE))
    fault_val = dps.get(DPS_FAULT)
    try:
        fault_int = int(fault_val) if fault_val is not None else 0
    except (TypeError, ValueError):
        fault_int = 0
    faults = decode_faults(fault_int)
    off_timer = normalize_timer_read(dps.get(DPS_OFF_TIMER))
    on_timer = normalize_timer_read(dps.get(DPS_ON_TIMER))
    result: dict[str, Any] = {
        "power": bool(dps.get(DPS_POWER)),
        "mode": (
            MODE_FRIENDLY[mode_key]
            if mode_key is not None and mode_key in MODE_FRIENDLY
            else dps.get(DPS_MODE)
        ),
        "mode_key": mode_key,
        "target_humidity_percent": dps.get(DPS_TARGET_HUMIDITY),
        "current_humidity_percent": dps.get(DPS_CURRENT_HUMIDITY),
        "child_lock": bool(dps.get(DPS_CHILD_LOCK)),
        "off_timer": off_timer,
        "on_timer": on_timer,
        "faults": faults,
        "faults_active": active_fault_names(faults),
        "tank_full": faults["tank_full"],
    }
    left = dps.get(DPS_OFF_TIMER_LEFT)
    if left is not None:
        try:
            result["off_timer_hours_remaining"] = int(left)
        except (TypeError, ValueError):
            result["off_timer_hours_remaining"] = left
    return result