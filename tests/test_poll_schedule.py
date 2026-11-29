import unittest
from datetime import datetime, timedelta, timezone

from registration_watcher.errors import ConfigurationError
from registration_watcher.poll_schedule import PollSchedule

OPENING_TIME = datetime(2026, 11, 30, 9, 0, tzinfo=timezone.utc)
NORMAL_INTERVAL_SECONDS = 60
FAST_INTERVAL_SECONDS = 15


class PollScheduleTests(unittest.TestCase):
    def test_without_opening_time_the_normal_interval_is_used(self):
        schedule = PollSchedule(NORMAL_INTERVAL_SECONDS)
        self.assertEqual(schedule.interval_seconds_at(OPENING_TIME), NORMAL_INTERVAL_SECONDS)

    def test_far_from_opening_the_normal_interval_is_used(self):
        schedule = PollSchedule(NORMAL_INTERVAL_SECONDS, OPENING_TIME)
        self.assertEqual(schedule.interval_seconds_at(OPENING_TIME - timedelta(hours=10)), NORMAL_INTERVAL_SECONDS)
        self.assertEqual(schedule.interval_seconds_at(OPENING_TIME + timedelta(hours=2)), NORMAL_INTERVAL_SECONDS)

    def test_window_edges_are_fast(self):
        schedule = PollSchedule(NORMAL_INTERVAL_SECONDS, OPENING_TIME)
        for offset_seconds in (-301, 1801):
            outside_time = OPENING_TIME + timedelta(seconds=offset_seconds)
            self.assertEqual(schedule.interval_seconds_at(outside_time), NORMAL_INTERVAL_SECONDS)
        for offset_seconds in (-300, 0, 1800):
            inside_time = OPENING_TIME + timedelta(seconds=offset_seconds)
            self.assertEqual(schedule.interval_seconds_at(inside_time), FAST_INTERVAL_SECONDS)

    def test_fast_interval_never_exceeds_the_normal_one(self):
        schedule = PollSchedule(5, OPENING_TIME)
        self.assertEqual(schedule.interval_seconds_at(OPENING_TIME), 5)

    def test_other_time_zones_are_compared_correctly(self):
        schedule = PollSchedule(NORMAL_INTERVAL_SECONDS, OPENING_TIME)
        same_moment_in_paris = OPENING_TIME.astimezone(timezone(timedelta(hours=1)))
        self.assertEqual(schedule.interval_seconds_at(same_moment_in_paris), FAST_INTERVAL_SECONDS)

    def test_invalid_inputs_are_rejected(self):
        with self.assertRaises(ConfigurationError):
            PollSchedule(-1)
        with self.assertRaises(ConfigurationError):
            PollSchedule(NORMAL_INTERVAL_SECONDS, datetime(2026, 11, 30, 9, 0))
        with self.assertRaises(ConfigurationError):
            PollSchedule(NORMAL_INTERVAL_SECONDS, OPENING_TIME).interval_seconds_at(datetime(2026, 11, 30, 9, 0))


if __name__ == "__main__":
    unittest.main()
