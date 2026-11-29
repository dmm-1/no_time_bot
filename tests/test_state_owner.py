import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from registration_watcher.errors import StateValidationError
from registration_watcher.state_owner import WatcherState, WatcherStateOwner


class WatcherStateOwnerTests(unittest.TestCase):
    def setUp(self):
        self._temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary_directory.cleanup)
        self.state_file_path = Path(self._temporary_directory.name) / "nested" / "state.json"

    def test_state_survives_a_restart(self):
        first_owner = WatcherStateOwner(self.state_file_path)
        saved_state = replace(WatcherState(), baseline_markers=frozenset({"bientot"}), consecutive_fetch_failures=3)
        first_owner.replace_state(saved_state)
        self.assertEqual(WatcherStateOwner(self.state_file_path).current_state, saved_state)

    def test_missing_file_gives_fresh_state(self):
        self.assertEqual(WatcherStateOwner(self.state_file_path).current_state, WatcherState())

    def test_corrupted_file_gives_fresh_state(self):
        self.state_file_path.parent.mkdir(parents=True)
        self.state_file_path.write_text("{ not json", encoding="utf-8")
        self.assertEqual(WatcherStateOwner(self.state_file_path).current_state, WatcherState())

    def test_wrongly_typed_file_content_gives_fresh_state(self):
        self.state_file_path.parent.mkdir(parents=True)
        self.state_file_path.write_text('{"consecutive_fetch_failures": "many"}', encoding="utf-8")
        self.assertEqual(WatcherStateOwner(self.state_file_path).current_state, WatcherState())

    def test_invalid_replacement_is_rejected_and_state_kept(self):
        owner = WatcherStateOwner(self.state_file_path)
        with self.assertRaises(StateValidationError):
            owner.replace_state(replace(WatcherState(), consecutive_fetch_failures=-1))
        with self.assertRaises(StateValidationError):
            owner.replace_state("not a state")  # type: ignore[arg-type]
        self.assertEqual(owner.current_state, WatcherState())

    def test_no_temporary_file_is_left_behind(self):
        owner = WatcherStateOwner(self.state_file_path)
        owner.replace_state(WatcherState(failure_alert_sent=True))
        self.assertEqual([path.name for path in self.state_file_path.parent.iterdir()], ["state.json"])


if __name__ == "__main__":
    unittest.main()
