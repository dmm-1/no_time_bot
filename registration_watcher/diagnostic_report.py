"""Diagnostic report: shows what the watcher understands from the page (used by --diagnose)."""

from registration_watcher.constants import (
    DIAGNOSTIC_EXCERPT_LENGTH,
    MARKER_LIST_SEPARATOR,
    REPORT_LINE_SEPARATOR,
)
from registration_watcher.registration_analyzer import build_snapshot, normalize_text


def build_diagnostic_report(visible_text: str) -> str:
    snapshot = build_snapshot(visible_text)
    normalized_text = normalize_text(visible_text)
    shown_text = snapshot.zone_text if snapshot.zone_found else normalized_text
    markers_text = MARKER_LIST_SEPARATOR.join(sorted(snapshot.present_markers)) or "none"
    report_lines = [
        f"Page text length: {len(normalized_text)} characters",
        f"Registration zone found: {snapshot.zone_found}",
        f"Tracked markers present: {markers_text}",
        "--- Text excerpt (normalized) ---",
        shown_text[:DIAGNOSTIC_EXCERPT_LENGTH],
    ]
    return REPORT_LINE_SEPARATOR.join(report_lines)
