from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, StrictBool, StrictInt

from meaco_mcp.dps import MODE_TO_DPS

ModeInput = Literal["smart_humidity", "laundry", "night", "purify"]
BoolInput = StrictBool
HumidityInput = Annotated[StrictInt, Field(ge=35, le=70, multiple_of=5)]
TimerHoursInput = Annotated[StrictInt, Field(ge=0, le=24)]

VALID_MODES: frozenset[str] = frozenset(MODE_TO_DPS)


class ValidationError(ValueError):
    pass


def parse_bool(value: bool, label: str = "value") -> bool:
    if not isinstance(value, bool):
        raise ValidationError(f"{label} must be a boolean (true or false)")
    return value


def parse_target_humidity(percent: int) -> int:
    if isinstance(percent, bool) or not isinstance(percent, int):
        raise ValidationError(
            "target humidity must be an integer percent between 35 and 70 "
            "(use a multiple of 5, e.g. 40, 45, 50)"
        )
    if percent < 35 or percent > 70:
        raise ValidationError(
            "target humidity must be between 35 and 70 percent; "
            f"got {percent}"
        )
    if percent % 5 != 0:
        raise ValidationError(
            "target humidity must be a multiple of 5 (35, 40, 45, …, 70); "
            f"got {percent} — pick the nearest valid step"
        )
    return percent


def parse_mode(mode: str) -> str:
    if not isinstance(mode, str):
        raise ValidationError(
            "mode must be one of: smart_humidity, laundry, night, purify"
        )
    key = mode.strip().lower()
    if key not in VALID_MODES:
        raise ValidationError(
            "mode must be one of: smart_humidity, laundry, night, purify"
        )
    return key


def parse_timer_hours(hours: int, label: str = "timer") -> int:
    if isinstance(hours, bool) or not isinstance(hours, int):
        raise ValidationError(
            f"{label} hours must be an integer 0–24 (0 cancels the timer)"
        )
    if hours < 0 or hours > 24:
        raise ValidationError(
            f"{label} hours must be 0–24 (0 cancels the timer); got {hours}"
        )
    return hours