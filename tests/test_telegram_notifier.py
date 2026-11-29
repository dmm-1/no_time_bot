import io
import json
import unittest
import urllib.error
from unittest import mock

from registration_watcher.constants import TELEGRAM_MAXIMUM_MESSAGE_LENGTH
from registration_watcher.errors import NotificationError
from registration_watcher.telegram_notifier import TelegramNotifier

SECRET_TOKEN = "123456:SECRET-TOKEN"


class FakeHttpResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exception_details):
        return False


def build_response(payload: dict) -> FakeHttpResponse:
    return FakeHttpResponse(json.dumps(payload).encode("utf-8"))


class TelegramNotifierTests(unittest.TestCase):
    def setUp(self):
        self.notifier = TelegramNotifier(SECRET_TOKEN, "42")

    def test_message_is_posted_as_json(self):
        with mock.patch("urllib.request.urlopen", return_value=build_response({"ok": True})) as fake_urlopen:
            self.notifier.send_text("hello")
        sent_request = fake_urlopen.call_args.args[0]
        self.assertEqual(json.loads(sent_request.data), {"chat_id": "42", "text": "hello"})

    def test_silent_message_asks_telegram_for_no_sound(self):
        with mock.patch("urllib.request.urlopen", return_value=build_response({"ok": True})) as fake_urlopen:
            self.notifier.send_text("quiet", silent=True)
        sent_fields = json.loads(fake_urlopen.call_args.args[0].data)
        self.assertTrue(sent_fields["disable_notification"])

    def test_long_message_is_truncated(self):
        with mock.patch("urllib.request.urlopen", return_value=build_response({"ok": True})) as fake_urlopen:
            self.notifier.send_text("x" * (TELEGRAM_MAXIMUM_MESSAGE_LENGTH + 100))
        sent_text = json.loads(fake_urlopen.call_args.args[0].data)["text"]
        self.assertEqual(len(sent_text), TELEGRAM_MAXIMUM_MESSAGE_LENGTH)

    def test_empty_message_is_rejected(self):
        with self.assertRaises(NotificationError):
            self.notifier.send_text("   ")

    def test_http_error_hides_the_token(self):
        http_error = urllib.error.HTTPError(f"https://x/bot{SECRET_TOKEN}/sendMessage", 401, "no", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=http_error):
            with self.assertRaises(NotificationError) as raised:
                self.notifier.send_text("hello")
        self.assertNotIn(SECRET_TOKEN, str(raised.exception))
        self.assertIn("401", str(raised.exception))

    def test_network_error_and_refusal_are_reported(self):
        with mock.patch("urllib.request.urlopen", side_effect=urllib.error.URLError("down")):
            with self.assertRaises(NotificationError):
                self.notifier.send_text("hello")
        with mock.patch("urllib.request.urlopen", return_value=build_response({"ok": False})):
            with self.assertRaises(NotificationError):
                self.notifier.send_text("hello")

    def test_missing_credentials_are_rejected(self):
        with self.assertRaises(NotificationError):
            TelegramNotifier("", "42")


if __name__ == "__main__":
    unittest.main()
