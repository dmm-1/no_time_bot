import threading
import unittest

from registration_watcher.alive_notice import AliveNoticeSender
from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.errors import ConfigurationError
from tests.support import RecordingNotifier, load_real_message_catalog

STALL_THRESHOLD_SECONDS = 300
NOTICE_INTERVAL_SECONDS = 21_600


class FakeClock:
    def __init__(self) -> None:
        self.current_time = 0.0

    def __call__(self) -> float:
        return self.current_time


class AliveNoticeTests(unittest.TestCase):
    def build(self, notifier=None):
        clock = FakeClock()
        heartbeat = CycleHeartbeat(clock)
        notifier = notifier or RecordingNotifier()
        sender = AliveNoticeSender(
            heartbeat, notifier, load_real_message_catalog(), threading.Event(),
            NOTICE_INTERVAL_SECONDS, STALL_THRESHOLD_SECONDS,
        )
        return clock, notifier, sender

    def test_notice_is_sent_quietly_with_cycle_age(self):
        clock, notifier, sender = self.build()
        clock.current_time = 42
        sender.send_notice_once()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertIn("toujours actif", notifier.sent_messages[0])
        self.assertIn("42", notifier.sent_messages[0])
        self.assertEqual(notifier.silent_flags, [True])

    def test_notice_is_sent_just_below_stall_threshold(self):
        clock, notifier, sender = self.build()
        clock.current_time = STALL_THRESHOLD_SECONDS - 1
        sender.send_notice_once()
        self.assertEqual(len(notifier.sent_messages), 1)

    def test_notice_is_skipped_when_watcher_looks_stuck(self):
        clock, notifier, sender = self.build()
        clock.current_time = STALL_THRESHOLD_SECONDS
        sender.send_notice_once()
        self.assertEqual(notifier.sent_messages, [])

    def test_delivery_failure_does_not_raise(self):
        _, notifier, sender = self.build(RecordingNotifier(failures_before_success=1))
        sender.send_notice_once()
        self.assertEqual(notifier.sent_messages, [])
        sender.send_notice_once()
        self.assertEqual(len(notifier.sent_messages), 1)

    def test_non_positive_interval_is_rejected(self):
        with self.assertRaises(ConfigurationError):
            AliveNoticeSender(
                CycleHeartbeat(), RecordingNotifier(), load_real_message_catalog(), threading.Event(), 0
            )


if __name__ == "__main__":
    unittest.main()
