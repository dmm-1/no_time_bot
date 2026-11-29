"""Cycle heartbeat: single owner of the time when the last cycle finished (SSOT).

The loop records progress here and the stall watchdog only reads it.
"""

from __future__ import annotations

import threading
import time
from typing import Callable


class CycleHeartbeat:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        if not callable(clock):
            raise TypeError("The clock must be a callable.")
        self._clock = clock
        # The lock is needed because the loop and the watchdog run in different threads.
        self._lock = threading.Lock()
        self._last_completion_time = clock()

    def record_cycle_completed(self) -> None:
        with self._lock:
            self._last_completion_time = self._clock()

    def seconds_since_last_completion(self) -> float:
        with self._lock:
            return self._clock() - self._last_completion_time
