from __future__ import annotations

DPS_POWER = "1"
DPS_TARGET_HUMIDITY = "2"
DPS_MODE = "4"
DPS_CHILD_LOCK = "14"
DPS_CURRENT_HUMIDITY = "16"
DPS_OFF_TIMER = "17"
DPS_OFF_TIMER_LEFT = "18"
DPS_FAULT = "19"
DPS_ON_TIMER = "101"

MODE_TO_DPS: dict[str, str] = {
    "smart_humidity": "manual",
    "laundry": "laundry",
    "night": "sleep",
    "purify": "purify",
}

DPS_TO_MODE: dict[str, str] = {v: k for k, v in MODE_TO_DPS.items()}

MODE_FRIENDLY: dict[str, str] = {
    "smart_humidity": "Smart Humidity",
    "laundry": "Smart Laundry",
    "night": "Night",
    "purify": "Air Purifying",
}

FAULT_BITS: list[tuple[str, int]] = [
    ("tank_full", 0),
    ("defrost", 1),
    ("e1", 2),
    ("e2", 3),
    ("l2", 4),
    ("l3_too_warm", 5),
    ("l4_too_cold", 6),
    ("wet", 7),
]


def decode_faults(value: int | None) -> dict[str, bool]:
    if value is None:
        return {name: False for name, _ in FAULT_BITS}
    out: dict[str, bool] = {}
    for name, bit in FAULT_BITS:
        out[name] = bool(int(value) & (1 << bit))
    return out


def active_fault_names(faults: dict[str, bool]) -> list[str]:
    return [name for name, on in faults.items() if on]


def dps_mode_to_tool(dps_val: str | None) -> str | None:
    if dps_val is None:
        return None
    return DPS_TO_MODE.get(str(dps_val).strip().lower())


def normalize_timer_read(raw: str | None) -> str:
    if raw is None or str(raw).strip() == "":
        return "cancel"
    val = str(raw).strip()
    if val.lower() == "cancel":
        return "cancel"
    return val.lower()


def hours_to_timer_dps(hours: int) -> str:
    if hours == 0:
        return "cancel"
    return f"{hours}h"


def on_timer_write_value(hours: int) -> str:
    return hours_to_timer_dps(hours)