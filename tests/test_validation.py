from typing import Any

import pytest

from meaco_mcp.validation import (
    ValidationError,
    parse_bool,
    parse_mode,
    parse_target_humidity,
    parse_timer_hours,
)


def test_target_humidity_range() -> None:
    assert parse_target_humidity(50) == 50
    with pytest.raises(ValidationError, match="between 35 and 70"):
        parse_target_humidity(30)
    with pytest.raises(ValidationError, match="multiple of 5"):
        parse_target_humidity(42)
    for bad_bool in (True, False):
        bad: Any = bad_bool
        with pytest.raises(ValidationError, match="must be an integer"):
            parse_target_humidity(bad)


def test_mode() -> None:
    assert parse_mode("night") == "night"
    with pytest.raises(ValidationError, match="smart_humidity"):
        parse_mode("turbo")


def test_timer() -> None:
    assert parse_timer_hours(0) == 0
    assert parse_timer_hours(24) == 24
    with pytest.raises(ValidationError, match="0–24"):
        parse_timer_hours(25)
    for bad_bool in (True, False):
        bad: Any = bad_bool
        with pytest.raises(ValidationError, match="must be an integer"):
            parse_timer_hours(bad)


def test_bool_validation() -> None:
    assert parse_bool(True, "power") is True
    assert parse_bool(False, "power") is False
    bad_values: tuple[Any, ...] = ("false", 1, 0, None)
    for bad in bad_values:
        with pytest.raises(ValidationError, match="must be a boolean"):
            parse_bool(bad, "power")