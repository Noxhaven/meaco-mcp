from __future__ import annotations

import threading
from typing import Any

import pytest

from meaco_mcp import controller as controller_mod
from meaco_mcp import device as device_mod
from meaco_mcp.controller import RETRY_ATTEMPTS, RETRY_DELAYS, MeacoController


def test_retry_delays_match_retry_attempts() -> None:
    assert len(RETRY_DELAYS) == RETRY_ATTEMPTS - 1


def test_config_value_error_is_not_retried_or_masked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    sleeps: list[float] = []
    monkeypatch.setattr(controller_mod.time, "sleep", sleeps.append)

    def broken_config() -> device_mod.TuyaLike:
        nonlocal calls
        calls += 1
        raise ValueError("Device id and local key required.")

    ctrl = MeacoController(device_factory=broken_config)
    with pytest.raises(ValueError, match="Device id and local key required"):
        ctrl.get_status_sync()

    assert calls == 1
    assert sleeps == []


def test_socket_closes_before_lock_releases_to_next_caller() -> None:
    events: list[str] = []
    close_started = threading.Event()
    allow_close_finish = threading.Event()
    second_started = threading.Event()

    class BlockingCloseDevice:
        def __init__(self, idx: int) -> None:
            self.idx = idx

        def status(self) -> dict[str, Any]:
            return {"dps": {"1": True, "16": 50}}

        def set_value(self, index: Any, value: Any) -> dict[str, Any]:
            return {"success": True}

        def close(self) -> None:
            events.append(f"close_start_{self.idx}")
            if self.idx == 0:
                close_started.set()
                allow_close_finish.wait(timeout=2)
            events.append(f"close_end_{self.idx}")

    counter = 0

    def factory() -> device_mod.TuyaLike:
        nonlocal counter
        idx = counter
        counter += 1
        events.append(f"open_{idx}")
        return BlockingCloseDevice(idx)

    ctrl = MeacoController(device_factory=factory)

    t1 = threading.Thread(target=ctrl.get_status_sync)
    t1.start()
    assert close_started.wait(timeout=2)

    def run_second() -> None:
        second_started.set()
        ctrl.get_status_sync()

    t2 = threading.Thread(target=run_second)
    t2.start()
    assert second_started.wait(timeout=2)
    threading.Event().wait(0.05)
    assert "open_1" not in events

    allow_close_finish.set()
    t1.join(timeout=2)
    t2.join(timeout=2)
    assert not t1.is_alive()
    assert not t2.is_alive()
    assert events == [
        "open_0",
        "close_start_0",
        "close_end_0",
        "open_1",
        "close_start_1",
        "close_end_1",
    ]


def test_connect_device_closes_probed_client_and_returns_fresh_client(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    created: list[FakeTinytuyaDevice] = []

    class FakeTinytuyaDevice:
        def __init__(
            self, dev_id: str, address: str, local_key: str, version: float
        ) -> None:
            self.dev_id = dev_id
            self.address = address
            self.local_key = local_key
            self.version = version
            self.closed = False
            self.status_calls = 0
            self.socket_persistent: bool | None = None
            created.append(self)

        def set_version(self, ver: float) -> None:
            self.version = ver

        def set_socketTimeout(self, _value: float) -> None:
            pass

        def set_socketRetryLimit(self, _value: int) -> None:
            pass

        def set_socketRetryDelay(self, _value: float) -> None:
            pass

        def set_socketPersistent(self, value: bool) -> None:
            self.socket_persistent = value

        def status(self) -> dict[str, Any]:
            self.status_calls += 1
            if self.version == 3.5:
                return {"Err": 901, "Error": "Network Error"}
            return {"dps": {"1": True}}

        def set_value(self, index: Any, value: Any) -> dict[str, Any]:
            return {"success": True}

        def close(self) -> None:
            self.closed = True

    monkeypatch.setattr(
        device_mod,
        "resolve_credentials",
        lambda: ("dev123", "key123", "192.0.2.50", None),
    )
    monkeypatch.setattr(device_mod.tinytuya, "Device", FakeTinytuyaDevice)

    ready = device_mod.connect_device()

    assert len(created) == 3
    failed_probe, ok_probe, returned = created
    assert failed_probe.version == 3.5 and failed_probe.closed is True
    assert ok_probe.version == 3.4 and ok_probe.status_calls == 1 and ok_probe.closed is True
    assert ready is returned
    assert ready is not ok_probe
    assert returned.version == 3.4
    assert returned.status_calls == 0
    assert returned.closed is False
    assert returned.socket_persistent is False
