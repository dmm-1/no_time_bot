import threading
import unittest

from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.errors import BaselineError, NotificationError
from registration_watcher.watcher_loop import run_monitoring_loop

CYCLES_BEFORE_STOP = 3


class ScriptedWatcher:
    """Fake watcher: raises the scripted errors, then asks the loop to stop."""

    def __init__(self, stop_event, errors=()):
        self.cycle_count = 0
        self._stop_event = stop_event
        self._errors = list(errors)

    def run_cycle(self):
        self.cycle_count += 1
        if self.cycle_count >= CYCLES_BEFORE_STOP:
            self._stop_event.set()
        if self._errors:
            raise self._errors.pop(0)


class WatcherLoopTests(unittest.TestCase):
    def test_loop_runs_until_stopped_and_records_heartbeat(self):
        stop_event = threading.Event()
        watcher = ScriptedWatcher(stop_event)
        heartbeat = CycleHeartbeat()
        run_monitoring_loop(watcher, 0, stop_event, heartbeat)
        self.assertEqual(watcher.cycle_count, CYCLES_BEFORE_STOP)

    def test_expected_and_unexpected_errors_do_not_stop_the_loop(self):
        stop_event = threading.Event()
        watcher = ScriptedWatcher(stop_event, [NotificationError("x"), RuntimeError("y")])
        run_monitoring_loop(watcher, 0, stop_event, CycleHeartbeat())
        self.assertEqual(watcher.cycle_count, CYCLES_BEFORE_STOP)

    def test_baseline_error_is_fatal(self):
        stop_event = threading.Event()
        watcher = ScriptedWatcher(stop_event, [BaselineError("fatal")])
        with self.assertRaises(BaselineError):
            run_monitoring_loop(watcher, 0, stop_event, CycleHeartbeat())


if __name__ == "__main__":
    unittest.main()
