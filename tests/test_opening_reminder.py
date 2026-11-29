import threading
import unittest
from datetime import datetime, timedelta, timezone

from registration_watcher.errors import ConfigurationError
from registration_watcher.opening_reminder import OpeningReminder
from tests.support import RecordingNotifier, load_real_message_catalog

OPENING_TIME = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, seconds_before_opening: float) -> None:
        self.current_time = OPENING_TIME - timedelta(seconds=seconds_before_opening)

    def __call__(self) -> datetime:
        return self.current_time


class OpeningReminderTests(unittest.TestCase):
    def build(self, seconds_before_opening, notifier=None):
        clock = FakeClock(seconds_before_opening)
        notifier = notifier or RecordingNotifier()
        reminder = OpeningReminder(OPENING_TIME, notifier, load_real_message_catalog(), threading.Event(), clock)
        return clock, notifier, reminder

    def test_nothing_is_sent_long_before_the_opening(self):
        _, notifier, reminder = self.build(3 * 3600)
        reminder.check_once()
        self.assertEqual(notifier.sent_messages, [])

    def test_each_reminder_is_sent_once_at_its_time(self):
        clock, notifier, reminder = self.build(30 * 60)
        reminder.check_once()
        reminder.check_once()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertIn("30 min", notifier.sent_messages[0])
        self.assertIn("30/11 à 09:00", notifier.sent_messages[0])
        clock.current_time = OPENING_TIME - timedelta(minutes=5)
        reminder.check_once()
        self.assertEqual(len(notifier.sent_messages), 2)
        self.assertIn("5 min", notifier.sent_messages[1])

    def test_several_due_reminders_at_start_give_a_single_message(self):
        _, notifier, reminder = self.build(3 * 60)
        reminder.check_once()
        reminder.check_once()
        self.assertEqual(len(notifier.sent_messages), 1)
        self.assertIn("3 min", notifier.sent_messages[0])

    def test_nothing_is_sent_at_or_after_the_opening(self):
        for seconds_before_opening in (0, -600):
            _, notifier, reminder = self.build(seconds_before_opening)
            reminder.check_once()
            self.assertEqual(notifier.sent_messages, [])

    def test_failed_delivery_is_retried(self):
        _, notifier, reminder = self.build(10 * 60, RecordingNotifier(failures_before_success=1))
        reminder.check_once()
        self.assertEqual(notifier.sent_messages, [])
        reminder.check_once()
        self.assertEqual(len(notifier.sent_messages), 1)

    def test_invalid_inputs_are_rejected(self):
        catalog = load_real_message_catalog()
        with self.assertRaises(ConfigurationError):
            OpeningReminder(datetime(2026, 11, 30, 9, 0), RecordingNotifier(), catalog, threading.Event())
        with self.assertRaises(ConfigurationError):
            OpeningReminder(OPENING_TIME, RecordingNotifier(), catalog, threading.Event(), lead_minutes=[])
        with self.assertRaises(ConfigurationError):
            OpeningReminder(OPENING_TIME, RecordingNotifier(), catalog, threading.Event(), lead_minutes=[0])


if __name__ == "__main__":
    unittest.main()
