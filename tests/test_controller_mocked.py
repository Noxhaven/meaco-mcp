from meaco_mcp.controller import MeacoController
from meaco_mcp.device import close_device, payload_error, _require_write


class FakeDevice:
    def __init__(self) -> None:
        self.writes: list[tuple[str, object]] = []
        self.closed = False
        self._dps = {
            "1": True,
            "2": 45,
            "4": "laundry",
            "14": True,
            "16": 60,
            "17": "2h",
            "19": 0,
            "101": "cancel",
        }

    def status(self):
        return {"dps": dict(self._dps)}

    def set_value(self, index, value):
        self.writes.append((str(index), value))
        self._dps[str(index)] = value
        return {"success": True}

    def close(self):
        self.closed = True


def test_controller_with_fake_device():
    fake = FakeDevice()
    ctrl = MeacoController(device_factory=lambda: fake)
    st = ctrl.get_status_sync()
    assert st["mode_key"] == "laundry"
    ctrl.set_power_sync(False)
    ctrl.set_mode_sync("night")
    ctrl.set_target_humidity_sync(40)
    ctrl.set_off_timer_sync(0)
    keys = [w[0] for w in fake.writes]
    assert "1" in keys and "4" in keys and "2" in keys and "17" in keys
    assert fake.closed is True


class FlakyDevice(FakeDevice):
    def __init__(self, fail_times: int) -> None:
        super().__init__()
        self.fail_times = fail_times
        self.status_calls = 0

    def status(self):
        self.status_calls += 1
        if self.status_calls <= self.fail_times:
            return {"Err": 901, "Error": "Network Error: Unable to Connect"}
        return super().status()


def test_get_status_retries_after_901():
    created: list[FlakyDevice] = []

    def factory():
        # First connection fails once; the retry gets a healthy device.
        dev = FlakyDevice(fail_times=1 if not created else 0)
        created.append(dev)
        return dev

    st = MeacoController(device_factory=factory).get_status_sync()
    assert st["current_humidity_percent"] == 60
    assert len(created) == 2


class FailingWriteDevice(FakeDevice):
    def __init__(self, fail: bool) -> None:
        super().__init__()
        self.fail = fail

    def set_value(self, index, value):
        if self.fail:
            return {"Err": 901, "Error": "Network Error: Unable to Connect"}
        return super().set_value(index, value)


def test_set_power_retries_after_failed_write():
    created: list[FailingWriteDevice] = []

    def factory():
        dev = FailingWriteDevice(fail=not created)
        created.append(dev)
        return dev

    msg = MeacoController(device_factory=factory).set_power_sync(False)
    assert msg == "power off"
    assert len(created) == 2
    assert created[1].writes == [("1", False)]


def test_payload_error_and_require_write():
    assert payload_error({"Err": 901}) == "901"
    assert payload_error({"dps": {"1": True}}) is None
    close_device(FakeDevice())
    try:
        _require_write({"Err": 901, "Error": "Network Error: Unable to Connect"}, "set_power")
    except ConnectionError as exc:
        assert "901" in str(exc)
        assert "set_power" in str(exc)
    else:
        raise AssertionError("expected ConnectionError")


def test_call_sh_json_args_are_not_double_closed():
    import subprocess
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "call.sh"
    # Source only the argument-parsing fragment by running bash against a
    # snippet that matches call.sh, and also check the file no longer uses
    # the broken ${2:-{}} expansion.
    text = script.read_text(encoding="utf-8")
    assert "ARGS=\"${2:-{}}\"" not in text
    snippet = r"""
    if [[ -n "${2:-}" ]]; then ARGS="$2"; else ARGS="{}"; fi
    printf "%s" "$ARGS"
    """
    out = subprocess.check_output(
        ["bash", "-c", snippet, "--", "set_power", '{"on":false}'],
        text=True,
    )
    assert out == '{"on":false}'
    empty = subprocess.check_output(["bash", "-c", snippet, "--", "get_status"], text=True)
    assert empty == "{}"
