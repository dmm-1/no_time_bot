"""Alive notice: sends a quiet 'still running' message at a fixed rhythm.

If these notices stop arriving, the computer or the watcher is down, even in cases
where the watcher cannot send any alert itself (power cut, shutdown, no network).
"""

from __future__ import annotations

import logging
import threading

from registration_watcher.constants import MESSAGE_ALIVE_NOTICE, STALL_THRESHOLD_SECONDS
from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.errors import ConfigurationError, NotificationError
from registration_watcher.messages import MessageCatalog
from registration_watcher.telegram_notifier import Notifier

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


class AliveNoticeSender:
    def __init__(
        self,
        heartbeat: CycleHeartbeat,
        notifier: Notifier,
        message_catalog: MessageCatalog,
        stop_event: threading.Event,
        notice_interval_seconds: float,
        stall_threshold_seconds: float = STALL_THRESHOLD_SECONDS,
    ) -> None:
        if notice_interval_seconds <= 0:
            raise ConfigurationError("The alive notice interval must be positive.")
        self._heartbeat = heartbeat
        self._notifier = notifier
        self._messages = message_catalog
        self._stop_event = stop_event
        self._notice_interval_seconds = notice_interval_seconds
        self._stall_threshold_seconds = stall_threshold_seconds

    def start(self) -> threading.Thread:
        notice_thread = threading.Thread(target=self._run, name="alive-notice", daemon=True)
        notice_thread.start()
        return notice_thread

    def send_notice_once(self) -> None:
        last_cycle_age_seconds = self._heartbeat.seconds_since_last_completion()
        # Never claim "alive" when the watcher looks stuck: the stall alert covers that case.
        if last_cycle_age_seconds >= self._stall_threshold_seconds:
            LOGGER.warning("Alive notice skipped: the watcher looks stuck.")
            return
        try:
            self._notifier.send_text(
                self._messages.render(MESSAGE_ALIVE_NOTICE, last_cycle_age_seconds=int(last_cycle_age_seconds)),
                silent=True,
            )
        except NotificationError:
            LOGGER.exception("Alive notice could not be delivered; will try at the next interval.")

    def _run(self) -> None:
        while not self._stop_event.wait(self._notice_interval_seconds):
            try:
                self.send_notice_once()
            except Exception:  # noqa: BLE001 - this thread must never die silently.
                LOGGER.exception("Alive notice failed unexpectedly.")
