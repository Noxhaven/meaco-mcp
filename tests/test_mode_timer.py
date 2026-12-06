from meaco_mcp.dps import (
    MODE_TO_DPS,
    dps_mode_to_tool,
    hours_to_timer_dps,
    normalize_timer_read,
    on_timer_write_value,
)


def test_mode_mapping():
    assert MODE_TO_DPS["smart_humidity"] == "manual"
    assert dps_mode_to_tool("sleep") == "night"
    assert dps_mode_to_tool("purify") == "purify"


def test_timer_enum():
    assert hours_to_timer_dps(0) == "cancel"
    assert hours_to_timer_dps(3) == "3h"
    assert on_timer_write_value(0) == "cancel"
    assert normalize_timer_read("Cancel") == "cancel"
    assert normalize_timer_read("12h") == "12h"