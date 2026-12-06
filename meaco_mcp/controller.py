from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Callable
from typing import Any, TypeVar

from meaco_mcp import device as device_mod
from meaco_mcp.dps import MODE_TO_DPS
from meaco_mcp.status import map_status
from meaco_mcp.validation import (
    parse_bool,
    parse_mode,
    parse_target_humidity,
    parse_timer_hours,
)

DeviceFactory = Callable[[], device_mod.TuyaLike]
T = TypeVar("T")
RETRY_DELAYS = (0.3, 0.8)
RETRY_ATTEMPTS = len(RETRY_DELAYS) + 1


class MeacoController:
    def __init__(self, device_factory: DeviceFactory | None = None) -> None:
        self._lock = threading.Lock()
        self._factory = device_factory or device_mod.connect_device

    def _run_with_retry(self, fn: Callable[[device_mod.TuyaLike], T]) -> T:
        last_err: Exception | None = None
        for attempt in range(RETRY_ATTEMPTS):
            try:
                with self._lock:
                    dev: device_mod.TuyaLike | None = None
                    try:
                        dev = self._factory()
                        return fn(dev)
                    finally:
                        device_mod.close_device(dev)
            except ValueError:
                raise
            except ConnectionError as exc:
                last_err = exc
            except Exception as exc:
                last_err = ConnectionError(
                    f"{device_mod.CONNECT_MESSAGE} ({exc.__class__.__name__})"
                )
            if attempt < RETRY_ATTEMPTS - 1:
                time.sleep(RETRY_DELAYS[attempt])
        if last_err is not None:
            raise last_err
        raise ConnectionError(device_mod.CONNECT_MESSAGE)

    def get_status_sync(self) -> dict[str, Any]:
        def _read(dev: device_mod.TuyaLike) -> dict[str, Any]:
            payload = dev.status()
            if not isinstance(payload, dict):
                raise ConnectionError(device_mod.CONNECT_MESSAGE)
            err = device_mod.payload_error(payload)
            if err:
                raise ConnectionError(f"{device_mod.CONNECT_MESSAGE} ({err})")
            return map_status(payload)

        return self._run_with_retry(_read)

    def set_power_sync(self, on: bool) -> str:
        flag = parse_bool(on, "power")
        self._run_with_retry(lambda dev: device_mod.set_power(dev, flag))
        return f"power {'on' if flag else 'off'}"

    def set_mode_sync(self, mode: str) -> str:
        key = parse_mode(mode)
        self._run_with_retry(lambda dev: device_mod.set_mode(dev, key))
        dps = MODE_TO_DPS[key]
        return f"mode set to {key} ({dps})"

    def set_target_humidity_sync(self, percent: int) -> str:
        value = parse_target_humidity(percent)
        self._run_with_retry(lambda dev: device_mod.set_target_humidity(dev, value))
        return f"target humidity set to {value}%"

    def set_child_lock_sync(self, on: bool) -> str:
        flag = parse_bool(on, "child_lock")
        self._run_with_retry(lambda dev: device_mod.set_child_lock(dev, flag))
        return f"child lock {'on' if flag else 'off'}"

    def set_off_timer_sync(self, hours: int) -> str:
        h = parse_timer_hours(hours, "off_timer")
        self._run_with_retry(lambda dev: device_mod.set_off_timer(dev, h))
        return "off timer cancelled" if h == 0 else f"off timer set to {h}h"

    def set_on_timer_sync(self, hours: int) -> str:
        h = parse_timer_hours(hours, "on_timer")
        self._run_with_retry(lambda dev: device_mod.set_on_timer(dev, h))
        return "on timer cancelled" if h == 0 else f"on timer set to {h}h"


async def run_sync(fn, *args, **kwargs):
    return await asyncio.to_thread(fn, *args, **kwargs)
