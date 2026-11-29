import unittest

from registration_watcher.errors import InvalidPageContentError
from registration_watcher.constants import ZONE_LENGTH_IN_CHARACTERS
from registration_watcher.registration_analyzer import (
    ChangeAssessment,
    assess_change,
    build_snapshot,
    find_vanished_markers,
    normalize_text,
)
from tests.support import build_closed_page_text, build_open_page_text, build_page_without_zone_text


class RegistrationAnalyzerTests(unittest.TestCase):
    def test_closed_page_exposes_every_tracked_marker(self):
        snapshot = build_snapshot(build_closed_page_text())
        self.assertTrue(snapshot.zone_found)
        self.assertEqual(
            snapshot.present_markers,
            frozenset(
                {"bientot", "ouverture lundi 30 novembre", "inscriptions closes", "complet", "toutes les places sont prises"}
            ),
        )

    def test_vanished_markers_mean_registration_suspected_open(self):
        baseline_markers = build_snapshot(build_closed_page_text()).present_markers
        open_snapshot = build_snapshot(build_open_page_text())
        self.assertEqual(
            assess_change(baseline_markers, open_snapshot),
            ChangeAssessment.REGISTRATION_SUSPECTED_OPEN,
        )
        self.assertEqual(
            find_vanished_markers(baseline_markers, open_snapshot),
            frozenset({"bientot", "ouverture lundi 30 novembre"}),
        )

    def test_unchanged_page_is_reported_unchanged(self):
        snapshot = build_snapshot(build_closed_page_text())
        self.assertEqual(assess_change(snapshot.present_markers, snapshot), ChangeAssessment.UNCHANGED)

    def test_case_accents_and_spaces_do_not_hide_markers(self):
        messy_text = "CHOISISSEZ   VOTRE\nINSCRIPTION  CLÔTURÉ  SONT\t TERMINÉES  BIENTÔT"
        snapshot = build_snapshot(messy_text)
        self.assertIn("cloture", snapshot.present_markers)
        self.assertIn("sont terminees", snapshot.present_markers)

    def test_empty_text_gives_missing_zone(self):
        snapshot = build_snapshot("")
        self.assertFalse(snapshot.zone_found)
        self.assertEqual(assess_change(frozenset({"cloture"}), snapshot), ChangeAssessment.ZONE_MISSING)

    def test_page_without_title_gives_missing_zone(self):
        self.assertFalse(build_snapshot(build_page_without_zone_text()).zone_found)

    def test_markers_beyond_zone_length_are_ignored(self):
        far_text = "choisissez votre inscription " + ("x " * ZONE_LENGTH_IN_CHARACTERS) + "cloture"
        self.assertNotIn("cloture", build_snapshot(far_text).present_markers)

    def test_non_text_content_is_rejected(self):
        with self.assertRaises(InvalidPageContentError):
            normalize_text(None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
