"""Watcher core: runs one check cycle and decides which alert (if any) to send.

Rule of thumb: the saved state changes only AFTER an alert was delivered, so a
failed delivery is retried at the next cycle instead of being lost.
"""

from __future__ import annotations

import logging
from dataclasses import replace

from registration_watcher.constants import (
    FETCH_FAILURE_ALERT_THRESHOLD,
    MARKER_LIST_SEPARATOR,
    MESSAGE_BASELINE_FAILURE_ALERT,
    MESSAGE_MONITORING_FAILURE_ALERT,
    MESSAGE_MONITORING_RECOVERED,
    MESSAGE_OPENING_ALERT,
    MESSAGE_STARTUP,
    MESSAGE_ZONE_MISSING_ALERT,
    MISSING_ZONE_CONFIRMATION_CYCLES,
)
from registration_watcher.errors import BaselineError, PageFetchError
from registration_watcher.messages import MessageCatalog
from registration_watcher.page_fetcher import PageFetcher
from registration_watcher.registration_analyzer import (
    ChangeAssessment,
    RegistrationSnapshot,
    assess_change,
    build_snapshot,
    find_vanished_markers,
)
from registration_watcher.state_owner import WatcherStateOwner
from registration_watcher.telegram_notifier import Notifier

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


def _join_markers(markers: frozenset[str]) -> str:
    return MARKER_LIST_SEPARATOR.join(sorted(markers))


class RegistrationWatcher:
    def __init__(
        self,
        page_fetcher: PageFetcher,
        notifier: Notifier,
        state_owner: WatcherStateOwner,
        message_catalog: MessageCatalog,
        target_url: str,
    ) -> None:
        self._page_fetcher = page_fetcher
        self._notifier = notifier
        self._state_owner = state_owner
        self._messages = message_catalog
        self._target_url = target_url

    def run_cycle(self) -> None:
        """Fetch the page once and react to what it shows."""
        LOGGER.info("Fetching the page.")
        try:
            visible_text = self._page_fetcher.fetch_visible_text()
        except PageFetchError as fetch_error:
            self._record_fetch_failure(fetch_error)
            return
        self._record_fetch_success()
        snapshot = build_snapshot(visible_text)
        LOGGER.info(
            "Page fetched. Zone found: %s. Markers present: %s.",
            snapshot.zone_found,
            _join_markers(snapshot.present_markers) or "none",
        )
        if self._state_owner.current_state.baseline_markers is None:
            self._establish_baseline(snapshot)
            return
        self._react_to_snapshot(snapshot)

    def _record_fetch_failure(self, fetch_error: PageFetchError) -> None:
        LOGGER.warning("Page fetch failed: %s", fetch_error)
        state = self._state_owner.current_state
        failure_count = state.consecutive_fetch_failures + 1
        alert_is_due = failure_count >= FETCH_FAILURE_ALERT_THRESHOLD and not state.failure_alert_sent
        if alert_is_due:
            self._notifier.send_text(
                self._messages.render(MESSAGE_MONITORING_FAILURE_ALERT, failure_count=failure_count)
            )
        self._state_owner.replace_state(
            replace(
                state,
                consecutive_fetch_failures=failure_count,
                failure_alert_sent=state.failure_alert_sent or alert_is_due,
            )
        )

    def _record_fetch_success(self) -> None:
        state = self._state_owner.current_state
        if state.consecutive_fetch_failures == 0:
            return
        if state.failure_alert_sent:
            self._notifier.send_text(self._messages.render(MESSAGE_MONITORING_RECOVERED))
        self._state_owner.replace_state(
            replace(state, consecutive_fetch_failures=0, failure_alert_sent=False)
        )

    def _establish_baseline(self, snapshot: RegistrationSnapshot) -> None:
        if not snapshot.zone_found or not snapshot.present_markers:
            self._notifier.send_text(
                self._messages.render(MESSAGE_BASELINE_FAILURE_ALERT, target_url=self._target_url)
            )
            raise BaselineError("First check found no registration zone or no tracked marker.")
        self._notifier.send_text(
            self._messages.render(
                MESSAGE_STARTUP,
                target_url=self._target_url,
                tracked_markers=_join_markers(snapshot.present_markers),
            )
        )
        self._state_owner.replace_state(
            replace(
                self._state_owner.current_state,
                baseline_markers=snapshot.present_markers,
                consecutive_missing_zone_cycles=0,
            )
        )

    def _react_to_snapshot(self, snapshot: RegistrationSnapshot) -> None:
        state = self._state_owner.current_state
        assessment = assess_change(state.baseline_markers, snapshot)
        LOGGER.info("Assessment: %s.", assessment.value)
        if assessment is ChangeAssessment.REGISTRATION_SUSPECTED_OPEN:
            self._alert_registration_opened(snapshot)
        elif assessment is ChangeAssessment.ZONE_MISSING:
            self._handle_missing_zone()
        elif state.consecutive_missing_zone_cycles != 0:
            self._state_owner.replace_state(replace(state, consecutive_missing_zone_cycles=0))

    def _alert_registration_opened(self, snapshot: RegistrationSnapshot) -> None:
        state = self._state_owner.current_state
        vanished_markers = find_vanished_markers(state.baseline_markers, snapshot)
        self._notifier.send_text(
            self._messages.render(
                MESSAGE_OPENING_ALERT,
                vanished_markers=_join_markers(vanished_markers),
                target_url=self._target_url,
            )
        )
        # The new page becomes the reference, so the same change is not announced twice.
        self._state_owner.replace_state(
            replace(
                state,
                baseline_markers=snapshot.present_markers,
                consecutive_missing_zone_cycles=0,
            )
        )

    def _handle_missing_zone(self) -> None:
        state = self._state_owner.current_state
        missing_cycles = state.consecutive_missing_zone_cycles + 1
        # Several cycles in a row are required, because one bad page load is common.
        if missing_cycles == MISSING_ZONE_CONFIRMATION_CYCLES:
            self._notifier.send_text(
                self._messages.render(MESSAGE_ZONE_MISSING_ALERT, target_url=self._target_url)
            )
        self._state_owner.replace_state(replace(state, consecutive_missing_zone_cycles=missing_cycles))
