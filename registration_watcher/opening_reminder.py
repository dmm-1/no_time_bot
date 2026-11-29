"""Opening reminder: warns the user by Telegram shortly before the announced opening time.

The page can only be changed by the organizers, but the user must be at the screen
the moment it opens: places went fast during the first registrations.
"""

from __future__ import annotations

import logging
import math
import threading
from datetime import datetime
from typing import Callable, Iterable

from registration_watcher.clock import current_utc_time
from registration_watcher.constants import (
    FAST_POLL_INTERVAL_SECONDS,
    MESSAGE_OPENING_REMINDER,
    OPENING_REMINDER_CHECK_INTERVAL_SECONDS,
    OPENING_REMINDER_LEAD_MINUTES,
    OPENING_TIME_DISPLAY_FORMAT,
    SECONDS_PER_MINUTE,
)
from registration_watcher.errors import ConfigurationError, NotificationError
from registration_watcher.messages import MessageCatalog
from registration_watcher.telegram_notifier import Notifier

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


class OpeningReminder:
    def __init__(
        self,
        opening_time: datetime,
        notifier: Notifier,
        message_catalog: MessageCatalog,
        stop_event: threading.Event,
        clock: Callable[[], datetime] = current_utc_time,
        lead_minutes: Iterable[int] = OPENING_REMINDER_LEAD_MINUTES,
        check_interval_seconds: float = OPENING_REMINDER_CHECK_INTERVAL_SECONDS,
    ) -> None:
        if opening_time.utcoffset() is None:
            raise ConfigurationError("The opening time must include a UTC offset.")
        lead_minutes_set = set(lead_minutes)
        if not lead_minutes_set or any(lead <= 0 for lead in lead_minutes_set):
            raise ConfigurationError("Reminder lead times must be positive numbers of minutes.")
        self._opening_time = opening_time
        self._notifier = notifier
        self._messages = message_catalog
        self._stop_event = stop_event
        self._clock = clock
        self._check_interval_seconds = check_interval_seconds
        # Private to the reminder thread: reminders not sent yet (each one is sent only once).
        self._pending_lead_minutes = lead_minutes_set

    def start(self) -> threading.Thread:
        reminder_thread = threading.Thread(target=self._run, name="opening-reminder", daemon=True)
        reminder_thread.start()
        return reminder_thread

    def check_once(self) -> None:
        seconds_to_opening = (self._opening_time - self._clock()).total_seconds()
        if seconds_to_opening <= 0:
            self._pending_lead_minutes.clear()
            return
        due_lead_minutes = {
            lead for lead in self._pending_lead_minutes if seconds_to_opening <= lead * SECONDS_PER_MINUTE
        }
        if not due_lead_minutes:
            return
        # One message even if several reminders are due (for example at start-up near the opening).
        remaining_minutes = max(1, math.ceil(seconds_to_opening / SECONDS_PER_MINUTE))
        try:
            self._notifier.send_text(
                self._messages.render(
                    MESSAGE_OPENING_REMINDER,
                    opening_time_text=self._opening_time.strftime(OPENING_TIME_DISPLAY_FORMAT),
                    remaining_minutes=remaining_minutes,
                    fast_poll_seconds=FAST_POLL_INTERVAL_SECONDS,
                )
            )
        except NotificationError:
            # Reminders stay pending, so the delivery is retried at the next check.
            LOGGER.exception("Opening reminder could not be delivered; will retry.")
            return
        self._pending_lead_minutes -= due_lead_minutes

    def _run(self) -> None:
        while not self._stop_event.wait(self._check_interval_seconds):
            try:
                self.check_once()
            except Exception:  # noqa: BLE001 - this thread must never die silently.
                LOGGER.exception("Opening reminder failed unexpectedly.")
