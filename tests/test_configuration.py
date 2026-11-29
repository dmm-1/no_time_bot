import tempfile
import unittest
from pathlib import Path

from registration_watcher.configuration import build_configuration, read_environment_file
from registration_watcher.constants import (
    DEFAULT_POLL_INTERVAL_SECONDS,
    DEFAULT_TARGET_URL,
    MINIMUM_POLL_INTERVAL_SECONDS,
)
from registration_watcher.errors import ConfigurationError

VALID_SETTINGS = {"TELEGRAM_BOT_TOKEN": "secret-token-value", "TELEGRAM_CHAT_ID": "12345"}


class ConfigurationTests(unittest.TestCase):
    def test_defaults_are_applied(self):
        configuration = build_configuration(VALID_SETTINGS)
        self.assertEqual(configuration.target_url, DEFAULT_TARGET_URL)
        self.assertEqual(configuration.poll_interval_seconds, DEFAULT_POLL_INTERVAL_SECONDS)

    def test_alive_notice_interval_default_edges_and_errors(self):
        self.assertEqual(build_configuration(VALID_SETTINGS).alive_notice_interval_seconds, 6 * 3600)
        for edge_value, expected_seconds in (("1", 3600), ("24", 24 * 3600)):
            settings = {**VALID_SETTINGS, "ALIVE_NOTICE_INTERVAL_HOURS": edge_value}
            self.assertEqual(build_configuration(settings).alive_notice_interval_seconds, expected_seconds)
        for bad_value in ("0", "25", "abc", ""):
            with self.assertRaises(ConfigurationError):
                build_configuration({**VALID_SETTINGS, "ALIVE_NOTICE_INTERVAL_HOURS": bad_value})

    def test_opening_time_absent_valid_and_invalid(self):
        self.assertIsNone(build_configuration(VALID_SETTINGS).opening_time)
        settings = {**VALID_SETTINGS, "OPENING_TIME": "2026-11-30T09:00:00+00:00"}
        self.assertEqual(build_configuration(settings).opening_time.isoformat(), "2026-11-30T09:00:00+00:00")
        for bad_value in ("2026-11-30T09:00:00", "tomorrow", "30/11/2026 9h"):
            with self.assertRaises(ConfigurationError):
                build_configuration({**VALID_SETTINGS, "OPENING_TIME": bad_value})

    def test_token_never_appears_in_repr(self):
        self.assertNotIn("secret-token-value", repr(build_configuration(VALID_SETTINGS)))

    def test_minimum_interval_is_accepted(self):
        settings = {**VALID_SETTINGS, "POLL_INTERVAL_SECONDS": str(MINIMUM_POLL_INTERVAL_SECONDS)}
        self.assertEqual(build_configuration(settings).poll_interval_seconds, MINIMUM_POLL_INTERVAL_SECONDS)

    def test_too_short_or_invalid_interval_is_rejected(self):
        for bad_value in (str(MINIMUM_POLL_INTERVAL_SECONDS - 1), "abc", ""):
            with self.assertRaises(ConfigurationError):
                build_configuration({**VALID_SETTINGS, "POLL_INTERVAL_SECONDS": bad_value})

    def test_missing_credentials_are_rejected_unless_not_required(self):
        with self.assertRaises(ConfigurationError):
            build_configuration({})
        self.assertEqual(build_configuration({}, require_telegram_credentials=False).telegram_bot_token, "")

    def test_non_https_url_is_rejected(self):
        with self.assertRaises(ConfigurationError):
            build_configuration({**VALID_SETTINGS, "TARGET_URL": "http://example.test"})

    def test_environment_file_parsing(self):
        with tempfile.TemporaryDirectory() as directory_name:
            file_path = Path(directory_name) / ".env"
            file_path.write_text('\ufeff# comment\nKEY_ONE="quoted value"\n\nKEY_TWO = plain\nbroken line\n', encoding="utf-8")
            self.assertEqual(read_environment_file(file_path), {"KEY_ONE": "quoted value", "KEY_TWO": "plain"})
            self.assertEqual(read_environment_file(Path(directory_name) / "missing.env"), {})


if __name__ == "__main__":
    unittest.main()
