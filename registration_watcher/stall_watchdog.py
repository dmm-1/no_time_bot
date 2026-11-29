"""Stall watchdog: warns the user by Telegram if the watcher stops finishing cycles.

Without it, a frozen browser or network call would look like a quiet, healthy watcher.
"""

from __future__ import annotations

import logging
import threading

from registration_watcher.constants import (
    MESSAGE_MONITORING_RECOVERED,
    MESSAGE_MONITORING_STALLED_ALERT,
    SECONDS_PER_MINUTE,
    STALL_THRESHOLD_SECONDS,
    WATCHDOG_CHECK_INTERVAL_SECONDS,
)
from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.errors import NotificationError
from registration_watcher.messages import MessageCatalog
from registration_watcher.telegram_notifier import Notifier

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


class StallWatchdog:
    def __init__(
        self,
        heartbeat: CycleHeartbeat,
        notifier: Notifier,
        message_catalog: MessageCatalog,
        stop_event: threading.Event,
        stall_threshold_seconds: float = STALL_THRESHOLD_SECONDS,
        check_interval_seconds: float = WATCHDOG_CHECK_INTERVAL_SECONDS,
    ) -> None:
        self._heartbeat = heartbeat
        self._notifier = notifier
        self._messages = message_catalog
        self._stop_event = stop_event
        self._stall_threshold_seconds = stall_threshold_seconds
        self._check_interval_seconds = check_interval_seconds
        # Private to the watchdog thread: remembers that the user was already warned.
        self._stall_alert_sent = False

    def start(self) -> threading.Thread:
        watchdog_thread = threading.Thread(target=self._run, name="stall-watchdog", daemon=True)
        watchdog_thread.start()
        return watchdog_thread

    def check_once(self) -> None:
        stalled_seconds = self._heartbeat.seconds_since_last_completion()
        is_stalled = stalled_seconds >= self._stall_threshold_seconds
        try:
            if is_stalled and not self._stall_alert_sent:
                stalled_minutes = int(stalled_seconds // SECONDS_PER_MINUTE)
                self._notifier.send_text(
                    self._messages.render(MESSAGE_MONITORING_STALLED_ALERT, stalled_minutes=stalled_minutes)
                )
                self._stall_alert_sent = True
            elif not is_stalled and self._stall_alert_sent:
                self._notifier.send_text(self._messages.render(MESSAGE_MONITORING_RECOVERED))
                self._stall_alert_sent = False
        except NotificationError:
            # The flag stays unchanged, so the same alert is retried at the next check.
            LOGGER.exception("Watchdog could not deliver its message; will retry.")

    def _run(self) -> None:
        while not self._stop_event.wait(self._check_interval_seconds):
            try:
                self.check_once()
            except Exception:  # noqa: BLE001 - the watchdog thread must never die silently.
                LOGGER.exception("Watchdog check failed unexpectedly.")
