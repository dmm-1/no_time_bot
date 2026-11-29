"""Poll schedule: decides how long to wait between two checks.

Around the announced opening time the watcher checks faster, so an opening is
seen within seconds instead of up to a minute.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from registration_watcher.constants import (
    FAST_POLL_INTERVAL_SECONDS,
    FAST_WINDOW_AFTER_OPENING_SECONDS,
    FAST_WINDOW_BEFORE_OPENING_SECONDS,
)
from registration_watcher.errors import ConfigurationError


class PollSchedule:
    def __init__(self, normal_interval_seconds: float, opening_time: Optional[datetime] = None) -> None:
        if normal_interval_seconds < 0:
            raise ConfigurationError("The poll interval cannot be negative.")
        if opening_time is not None and opening_time.utcoffset() is None:
            raise ConfigurationError("The opening time must include a UTC offset.")
        self._normal_interval_seconds = normal_interval_seconds
        self._opening_time = opening_time

    def interval_seconds_at(self, current_time: datetime) -> float:
        if self._opening_time is None:
            return self._normal_interval_seconds
        if current_time.utcoffset() is None:
            raise ConfigurationError("The current time must include a UTC offset.")
        seconds_to_opening = (self._opening_time - current_time).total_seconds()
        is_inside_fast_window = (
            -FAST_WINDOW_AFTER_OPENING_SECONDS <= seconds_to_opening <= FAST_WINDOW_BEFORE_OPENING_SECONDS
        )
        if is_inside_fast_window:
            return min(FAST_POLL_INTERVAL_SECONDS, self._normal_interval_seconds)
        return self._normal_interval_seconds
