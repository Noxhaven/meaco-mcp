import pytest

from meaco_mcp.validation import ValidationError, parse_mode, parse_target_humidity, parse_timer_hours


def test_target_humidity_range():
    assert parse_target_humidity(50) == 50
    with pytest.raises(ValidationError, match="between 35 and 70"):
        parse_target_humidity(30)
    with pytest.raises(ValidationError, match="multiple of 5"):
        parse_target_humidity(42)


def test_mode():
    assert parse_mode("night") == "night"
    with pytest.raises(ValidationError, match="smart_humidity"):
        parse_mode("turbo")


def test_timer():
    assert parse_timer_hours(0) == 0
    assert parse_timer_hours(24) == 24
    with pytest.raises(ValidationError, match="0–24"):
        parse_timer_hours(25)