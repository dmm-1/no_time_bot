import tempfile
import unittest
from pathlib import Path

from registration_watcher.constants import FETCH_FAILURE_ALERT_THRESHOLD, MISSING_ZONE_CONFIRMATION_CYCLES
from registration_watcher.errors import BaselineError, NotificationError, PageFetchError
from registration_watcher.state_owner import WatcherStateOwner
from registration_watcher.watcher import RegistrationWatcher
from tests.support import (
    TARGET_URL_FOR_TESTS,
    FakePageFetcher,
    RecordingNotifier,
    build_closed_page_text,
    build_open_page_text,
    build_page_without_zone_text,
    build_zone_without_markers_text,
    load_real_message_catalog,
)


class RegistrationWatcherTests(unittest.TestCase):
    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.state_file_path = Path(self._temporary_directory.name) / "state.json"

    def build_watcher(self, outcomes, notifier=None):
        notifier = notifier or RecordingNotifier()
        state_owner = WatcherStateOwner(self.state_file_path)
        watcher = RegistrationWatcher(
            FakePageFetcher(outcomes), notifier, state_owner, load_real_message_catalog(), TARGET_URL_FOR_TESTS
        )
        return watcher, notifier, state_owner

    def test_first_cycle_sets_baseline_and_confirms_start(self):
        watcher, notifier, state_owner = self.build_watcher([build_closed_page_text()])
        watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertIn("Avertisseur actif", notifier.sent_messages[0])
        self.assertIn("bientot", state_owner.current_state.baseline_markers)

    def test_unchanged_page_sends_nothing_more(self):
        watcher, notifier, _ = self.build_watcher([build_closed_page_text()] * 3)
        for _ in range(3):
            watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 1)

    def test_opening_sends_one_alert_only(self):
        watcher, notifier, _ = self.build_watcher(
            [build_closed_page_text(), build_open_page_text(), build_open_page_text()]
        )
        for _ in range(3):
            watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 2)
        self.assertIn("INSCRIPTIONS PEUT-ÊTRE OUVERTES", notifier.sent_messages[1])

    def test_failed_alert_delivery_is_retried_next_cycle(self):
        notifier = RecordingNotifier()
        watcher, _, _ = self.build_watcher(
            [build_closed_page_text(), build_open_page_text(), build_open_page_text()], notifier
        )
        watcher.run_cycle()
        notifier._remaining_failures = 1
        with self.assertRaises(NotificationError):
            watcher.run_cycle()
        watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 2)
        self.assertIn("OUVERTES", notifier.sent_messages[1])

    def test_baseline_without_markers_is_fatal_and_warns_the_user(self):
        watcher, notifier, _ = self.build_watcher([build_zone_without_markers_text()])
        with self.assertRaises(BaselineError):
            watcher.run_cycle()
        self.assertIn("Démarrage impossible", notifier.sent_messages[0])

    def test_failure_alert_is_sent_once_then_recovery_is_announced(self):
        failures = [PageFetchError("boom")] * (FETCH_FAILURE_ALERT_THRESHOLD + 2)
        watcher, notifier, state_owner = self.build_watcher(
            [build_closed_page_text(), *failures, build_closed_page_text()]
        )
        for _ in range(len(failures) + 2):
            watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 3)
        self.assertIn("en difficulté", notifier.sent_messages[1])
        self.assertIn("rétablie", notifier.sent_messages[2])
        self.assertEqual(state_owner.current_state.consecutive_fetch_failures, 0)

    def test_missing_zone_alerts_only_after_confirmation_cycles(self):
        pages = [build_closed_page_text()] + [build_page_without_zone_text()] * (MISSING_ZONE_CONFIRMATION_CYCLES + 1)
        watcher, notifier, _ = self.build_watcher(pages)
        watcher.run_cycle()
        watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 1)
        watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 2)
        watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 2)

    def test_single_bad_load_does_not_trigger_alert(self):
        watcher, notifier, state_owner = self.build_watcher(
            [build_closed_page_text(), build_page_without_zone_text(), build_closed_page_text()]
        )
        for _ in range(3):
            watcher.run_cycle()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertEqual(state_owner.current_state.consecutive_missing_zone_cycles, 0)


if __name__ == "__main__":
    unittest.main()
