"""Monitoring loop: runs watcher cycles at a fixed rhythm until asked to stop."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from typing import Callable

from registration_watcher.clock import current_utc_time
from registration_watcher.constants import MINIMUM_SLEEP_SECONDS
from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.errors import BaselineError, WatcherError
from registration_watcher.poll_schedule import PollSchedule
from registration_watcher.watcher import RegistrationWatcher

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


def run_monitoring_loop(
    watcher: RegistrationWatcher,
    poll_schedule: PollSchedule,
    stop_event: threading.Event,
    heartbeat: CycleHeartbeat,
    clock: Callable[[], datetime] = current_utc_time,
) -> None:
    while not stop_event.is_set():
        cycle_start_time = time.monotonic()
        _run_cycle_safely(watcher)
        heartbeat.record_cycle_completed()
        elapsed_seconds = time.monotonic() - cycle_start_time
        LOGGER.info("Cycle finished in %.1f seconds.", elapsed_seconds)
        # Sleep only the remaining time, so slow cycles do not stretch the rhythm.
        interval_seconds = poll_schedule.interval_seconds_at(clock())
        stop_event.wait(max(MINIMUM_SLEEP_SECONDS, interval_seconds - elapsed_seconds))


def _run_cycle_safely(watcher: RegistrationWatcher) -> None:
    try:
        watcher.run_cycle()
    except BaselineError:
        raise
    except WatcherError:
        LOGGER.exception("Cycle failed with an expected error; will retry.")
    except Exception:  # noqa: BLE001 - the watcher must survive any unexpected problem.
        LOGGER.exception("Cycle failed with an unexpected error; will retry.")
