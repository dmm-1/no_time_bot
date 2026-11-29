"""Analyzer: pure logic that turns page text into a snapshot and judges a change.

No network and no disk here, so every rule is easy to unit test.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from registration_watcher.constants import (
    TRACKED_MARKERS,
    ZONE_ANCHOR_TEXT,
    ZONE_LENGTH_IN_CHARACTERS,
)
from registration_watcher.errors import InvalidPageContentError


class ChangeAssessment(Enum):
    UNCHANGED = "unchanged"
    REGISTRATION_SUSPECTED_OPEN = "registration_suspected_open"
    ZONE_MISSING = "zone_missing"


@dataclass(frozen=True)
class RegistrationSnapshot:
    zone_found: bool
    zone_text: str
    present_markers: frozenset[str]


def normalize_text(raw_text: str) -> str:
    """Lowercase, remove accents and collapse spaces, so small style edits do not matter."""
    if not isinstance(raw_text, str):
        raise InvalidPageContentError("Page content must be text.")
    decomposed_text = unicodedata.normalize("NFKD", raw_text)
    without_accents = "".join(char for char in decomposed_text if not unicodedata.combining(char))
    return " ".join(without_accents.lower().split())


def extract_registration_zone(normalized_text: str) -> Optional[str]:
    """Return the text that follows the section title, or None if the title is absent."""
    anchor_position = normalized_text.find(ZONE_ANCHOR_TEXT)
    if anchor_position < 0:
        return None
    return normalized_text[anchor_position : anchor_position + ZONE_LENGTH_IN_CHARACTERS]


def build_snapshot(visible_text: str) -> RegistrationSnapshot:
    zone_text = extract_registration_zone(normalize_text(visible_text))
    if zone_text is None:
        return RegistrationSnapshot(zone_found=False, zone_text="", present_markers=frozenset())
    present_markers = frozenset(marker for marker in TRACKED_MARKERS if marker in zone_text)
    return RegistrationSnapshot(zone_found=True, zone_text=zone_text, present_markers=present_markers)


def find_vanished_markers(
    baseline_markers: frozenset[str],
    snapshot: RegistrationSnapshot,
) -> frozenset[str]:
    return baseline_markers - snapshot.present_markers


def assess_change(
    baseline_markers: frozenset[str],
    snapshot: RegistrationSnapshot,
) -> ChangeAssessment:
    """Registrations are suspected open when a 'coming soon' marker disappears."""
    if not snapshot.zone_found:
        return ChangeAssessment.ZONE_MISSING
    if find_vanished_markers(baseline_markers, snapshot):
        return ChangeAssessment.REGISTRATION_SUSPECTED_OPEN
    return ChangeAssessment.UNCHANGED
