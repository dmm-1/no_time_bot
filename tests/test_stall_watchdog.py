import threading
import unittest

from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.stall_watchdog import StallWatchdog
from tests.support import RecordingNotifier, load_real_message_catalog

THRESHOLD_SECONDS = 300


class FakeClock:
    def __init__(self) -> None:
        self.current_time = 0.0

    def __call__(self) -> float:
        return self.current_time


class StallWatchdogTests(unittest.TestCase):
    def build(self, notifier=None):
        clock = FakeClock()
        heartbeat = CycleHeartbeat(clock)
        notifier = notifier or RecordingNotifier()
        watchdog = StallWatchdog(
            heartbeat, notifier, load_real_message_catalog(), threading.Event(), THRESHOLD_SECONDS, 1
        )
        return clock, heartbeat, notifier, watchdog

    def test_no_alert_while_cycles_complete_in_time(self):
        clock, heartbeat, notifier, watchdog = self.build()
        clock.current_time = THRESHOLD_SECONDS - 1
        watchdog.check_once()
        self.assertEqual(notifier.sent_messages, [])

    def test_alert_exactly_at_threshold_and_only_once(self):
        clock, _, notifier, watchdog = self.build()
        clock.current_time = THRESHOLD_SECONDS
        watchdog.check_once()
        clock.current_time = THRESHOLD_SECONDS * 2
        watchdog.check_once()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertIn("bloquée", notifier.sent_messages[0])

    def test_recovery_message_after_a_new_cycle(self):
        clock, heartbeat, notifier, watchdog = self.build()
        clock.current_time = THRESHOLD_SECONDS
        watchdog.check_once()
        heartbeat.record_cycle_completed()
        watchdog.check_once()
        self.assertEqual(len(notifier.sent_messages), 2)
        self.assertIn("rétablie", notifier.sent_messages[1])

    def test_failed_delivery_is_retried_at_next_check(self):
        clock, _, notifier, watchdog = self.build(RecordingNotifier(failures_before_success=1))
        clock.current_time = THRESHOLD_SECONDS
        watchdog.check_once()
        self.assertEqual(notifier.sent_messages, [])
        watchdog.check_once()
        self.assertEqual(len(notifier.sent_messages), 1)

    def test_invalid_clock_is_rejected(self):
        with self.assertRaises(TypeError):
            CycleHeartbeat("not callable")  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
