from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Protocol

import tinytuya

from meaco_mcp.dps import (
    DPS_CHILD_LOCK,
    DPS_MODE,
    DPS_OFF_TIMER,
    DPS_ON_TIMER,
    DPS_POWER,
    DPS_TARGET_HUMIDITY,
    MODE_TO_DPS,
    on_timer_write_value,
    hours_to_timer_dps,
)

MEACO_PRODUCT_ID = "enfzbqosid8fyyrs"
CONNECT_MESSAGE = (
    "Could not reach the Meaco on your LAN. Set MEACO_HOST to the device IP, "
    "run `meaco-mcp scan` or `python -m tinytuya wizard` to refresh devices.json, "
    "and ensure the dehumidifier is on the same network."
)


class TuyaLike(Protocol):
    def status(self) -> dict[str, Any]: ...

    def set_value(self, index: Any, value: Any) -> dict[str, Any] | None: ...


def _parse_version(raw: str | float | int | None) -> float | None:
    if raw is None:
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def load_devices_file(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        if "devices" in data and isinstance(data["devices"], list):
            return data["devices"]
        return [data]
    raise ValueError(f"Unrecognized devices file format: {path}")


def pick_device_record(
    records: list[dict[str, Any]], device_id: str | None
) -> dict[str, Any]:
    if device_id:
        for row in records:
            if str(row.get("id") or row.get("gwId") or "") == device_id:
                return row
        raise ValueError(f"Device id {device_id!r} not found in devices file")
    meaco = [
        r
        for r in records
        if str(r.get("product") or r.get("product_id") or "") == MEACO_PRODUCT_ID
    ]
    if len(meaco) == 1:
        return meaco[0]
    if len(records) == 1:
        return records[0]
    if len(meaco) > 1:
        raise ValueError(
            "Multiple Meaco Arete Two devices in devices file; set MEACO_DEVICE_ID"
        )
    if len(records) > 1:
        raise ValueError(
            "Multiple devices in devices file; set MEACO_DEVICE_ID to one id"
        )
    raise ValueError("No devices in devices file")


def resolve_credentials() -> tuple[str, str, str | None, float | None]:
    dev_id = os.environ.get("MEACO_DEVICE_ID")
    local_key = os.environ.get("MEACO_LOCAL_KEY")
    host = (os.environ.get("MEACO_HOST") or "").strip() or None
    version = _parse_version(os.environ.get("MEACO_VERSION"))

    devices_file = os.environ.get("MEACO_DEVICES_FILE")
    if devices_file:
        path = Path(devices_file).expanduser()
        if path.is_file():
            record = pick_device_record(load_devices_file(path), dev_id)
            dev_id = dev_id or str(record.get("id") or record.get("gwId") or "")
            local_key = local_key or str(record.get("key") or record.get("local_key") or "")
            if not host:
                ip = record.get("ip") or record.get("address")
                if ip:
                    host = str(ip).strip() or None
            if version is None:
                version = _parse_version(record.get("version"))

    if not dev_id or not local_key:
        raise ValueError(
            "Device id and local key required. Set MEACO_DEVICES_FILE "
            "(tinytuya devices.json) or MEACO_DEVICE_ID and MEACO_LOCAL_KEY."
        )
    return dev_id, local_key, host, version


def scan_for_host(dev_id: str) -> str | None:
    try:
        found = tinytuya.deviceScan(verbose=False)
    except Exception:
        return None
    if not isinstance(found, dict):
        return None
    for ip, meta in found.items():
        if not isinstance(meta, dict):
            continue
        if str(meta.get("gwId") or meta.get("id") or "") == dev_id:
            return str(ip)
        if dev_id in (meta.get("name") or ""):
            return str(ip)
    return None


def payload_error(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return None
    err = payload.get("Err") or payload.get("Error")
    if err in (None, "", 0, "0"):
        return None
    return str(err)


def _status_ok(payload: dict[str, Any] | None) -> bool:
    if not payload or not isinstance(payload, dict):
        return False
    if payload_error(payload):
        return False
    dps = payload.get("dps")
    if isinstance(dps, dict) and dps:
        return True
    if any(str(k).isdigit() for k in payload.keys()):
        return True
    return False


def close_device(device: TuyaLike | None) -> None:
    if device is None:
        return
    for name in ("close", "close_socket"):
        fn = getattr(device, name, None)
        if callable(fn):
            try:
                fn()
            except Exception:
                pass
            return
    fn = getattr(device, "_check_socket_close", None)
    if callable(fn):
        try:
            fn(True)
        except Exception:
            pass


def configure_device(device: TuyaLike) -> TuyaLike:
    for name, value in (
        ("set_socketTimeout", 5),
        ("set_socketRetryLimit", 2),
        ("set_socketRetryDelay", 0.4),
        ("set_socketPersistent", False),
    ):
        fn = getattr(device, name, None)
        if callable(fn):
            try:
                fn(value)
            except Exception:
                pass
    return device


def connect_device() -> TuyaLike:
    dev_id, local_key, host, version = resolve_credentials()
    if not host:
        host = scan_for_host(dev_id)
    address = host if host else "Auto"

    fallback = [3.5, 3.4, 3.3]
    if version is not None:
        versions = [version] + [v for v in fallback if v != version]
    else:
        versions = list(fallback)

    last_err: Exception | None = None
    for ver in versions:
        device = tinytuya.Device(dev_id, address, local_key, version=ver)
        device.set_version(ver)
        configure_device(device)
        try:
            payload = device.status()
        except Exception as exc:
            last_err = exc
            close_device(device)
            continue
        if _status_ok(payload):
            close_device(device)
            # Return a fresh client. The probe status() above can leave a
            # half-closed Tuya socket, and callers do their own I/O.
            ready = tinytuya.Device(dev_id, address, local_key, version=ver)
            ready.set_version(ver)
            return configure_device(ready)
        last_err = RuntimeError(str(payload_error(payload) or "unknown"))
        close_device(device)

    detail = f" ({last_err})" if last_err else ""
    raise ConnectionError(f"{CONNECT_MESSAGE}{detail}")


def _require_write(payload: dict[str, Any] | None, action: str) -> None:
    err = payload_error(payload)
    if err:
        raise ConnectionError(f"{CONNECT_MESSAGE} ({action}: {err})")


def set_power(device: TuyaLike, on: bool) -> None:
    _require_write(device.set_value(DPS_POWER, on), "set_power")


def set_mode(device: TuyaLike, mode_key: str) -> None:
    _require_write(device.set_value(DPS_MODE, MODE_TO_DPS[mode_key]), "set_mode")


def set_target_humidity(device: TuyaLike, percent: int) -> None:
    _require_write(device.set_value(DPS_TARGET_HUMIDITY, percent), "set_target_humidity")


def set_child_lock(device: TuyaLike, on: bool) -> None:
    _require_write(device.set_value(DPS_CHILD_LOCK, on), "set_child_lock")


def set_off_timer(device: TuyaLike, hours: int) -> None:
    _require_write(device.set_value(DPS_OFF_TIMER, hours_to_timer_dps(hours)), "set_off_timer")


def set_on_timer(device: TuyaLike, hours: int) -> None:
    _require_write(device.set_value(DPS_ON_TIMER, on_timer_write_value(hours)), "set_on_timer")
