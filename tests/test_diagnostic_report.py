import unittest

from registration_watcher.diagnostic_report import build_diagnostic_report
from tests.support import build_closed_page_text, build_page_without_zone_text


class DiagnosticReportTests(unittest.TestCase):
    def test_report_shows_zone_and_markers(self):
        report_text = build_diagnostic_report(build_closed_page_text())
        self.assertIn("Registration zone found: True", report_text)
        self.assertIn("bientot", report_text)

    def test_report_for_missing_zone_still_shows_page_text(self):
        report_text = build_diagnostic_report(build_page_without_zone_text())
        self.assertIn("Registration zone found: False", report_text)
        self.assertIn("accueil programme contact", report_text)

    def test_report_for_empty_page_does_not_crash(self):
        self.assertIn("none", build_diagnostic_report(""))


if __name__ == "__main__":
    unittest.main()
