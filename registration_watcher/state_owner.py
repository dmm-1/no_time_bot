"""State owner: the single source of truth for what the watcher remembers (SSOT).

It is created once in main.py and injected everywhere. Other modules read
`current_state` and ask `replace_state` to change it; they never keep a copy.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from registration_watcher.constants import TEMPORARY_FILE_SUFFIX, TEXT_ENCODING
from registration_watcher.errors import StatePersistenceError, StateValidationError

STATE_KEY_BASELINE_MARKERS = "baseline_markers"
STATE_KEY_FETCH_FAILURES = "consecutive_fetch_failures"
STATE_KEY_FAILURE_ALERT_SENT = "failure_alert_sent"
STATE_KEY_MISSING_ZONE_CYCLES = "consecutive_missing_zone_cycles"
JSON_INDENT_SPACES = 2

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class WatcherState:
    baseline_markers: Optional[frozenset[str]] = None
    consecutive_fetch_failures: int = 0
    failure_alert_sent: bool = False
    consecutive_missing_zone_cycles: int = 0


class WatcherStateOwner:
    def __init__(self, state_file_path: Path) -> None:
        if not isinstance(state_file_path, Path):
            raise StateValidationError("The state file path must be a Path.")
        self._state_file_path = state_file_path
        self._current_state = self._read_state_from_disk()

    @property
    def current_state(self) -> WatcherState:
        return self._current_state

    def replace_state(self, new_state: WatcherState) -> None:
        """Validate, save to disk, then expose the new state (disk first, so no half update)."""
        _validate_state(new_state)
        self._write_state_to_disk(new_state)
        self._current_state = new_state

    def _read_state_from_disk(self) -> WatcherState:
        if not self._state_file_path.is_file():
            return WatcherState()
        try:
            payload = json.loads(self._state_file_path.read_text(encoding=TEXT_ENCODING))
            return _state_from_dictionary(payload)
        except (OSError, ValueError, StateValidationError):
            # A broken file must not stop the watcher: start again from a fresh reference.
            LOGGER.warning("State file unreadable; starting with a fresh state.")
            return WatcherState()

    def _write_state_to_disk(self, state: WatcherState) -> None:
        temporary_path = self._state_file_path.with_suffix(TEMPORARY_FILE_SUFFIX)
        try:
            self._state_file_path.parent.mkdir(parents=True, exist_ok=True)
            serialized_state = json.dumps(_state_to_dictionary(state), indent=JSON_INDENT_SPACES)
            temporary_path.write_text(serialized_state, encoding=TEXT_ENCODING)
            # os.replace is atomic: a crash cannot leave a half-written state file.
            os.replace(temporary_path, self._state_file_path)
        except OSError as write_error:
            raise StatePersistenceError("Could not save the watcher state.") from write_error


def _state_to_dictionary(state: WatcherState) -> dict[str, object]:
    markers = None if state.baseline_markers is None else sorted(state.baseline_markers)
    return {
        STATE_KEY_BASELINE_MARKERS: markers,
        STATE_KEY_FETCH_FAILURES: state.consecutive_fetch_failures,
        STATE_KEY_FAILURE_ALERT_SENT: state.failure_alert_sent,
        STATE_KEY_MISSING_ZONE_CYCLES: state.consecutive_missing_zone_cycles,
    }


def _state_from_dictionary(payload: object) -> WatcherState:
    if not isinstance(payload, dict):
        raise StateValidationError("The state file must contain a JSON object.")
    raw_markers = payload.get(STATE_KEY_BASELINE_MARKERS)
    markers_are_valid = raw_markers is None or (
        isinstance(raw_markers, list) and all(isinstance(marker, str) for marker in raw_markers)
    )
    if not markers_are_valid:
        raise StateValidationError("Baseline markers must be a list of text values.")
    loaded_state = WatcherState(
        baseline_markers=None if raw_markers is None else frozenset(raw_markers),
        consecutive_fetch_failures=payload.get(STATE_KEY_FETCH_FAILURES, 0),
        failure_alert_sent=payload.get(STATE_KEY_FAILURE_ALERT_SENT, False),
        consecutive_missing_zone_cycles=payload.get(STATE_KEY_MISSING_ZONE_CYCLES, 0),
    )
    _validate_state(loaded_state)
    return loaded_state


def _is_non_negative_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _validate_state(state: object) -> None:
    if not isinstance(state, WatcherState):
        raise StateValidationError("The new state must be a WatcherState.")
    counters_are_valid = _is_non_negative_integer(state.consecutive_fetch_failures) and (
        _is_non_negative_integer(state.consecutive_missing_zone_cycles)
    )
    if not counters_are_valid:
        raise StateValidationError("State counters must be non-negative integers.")
    if not isinstance(state.failure_alert_sent, bool):
        raise StateValidationError("The failure alert flag must be a boolean.")
    if state.baseline_markers is not None and not isinstance(state.baseline_markers, frozenset):
        raise StateValidationError("Baseline markers must be a frozenset or None.")
