"""Telegram notifier: sends alert texts through the Telegram Bot API (standard library only).

Error messages never contain the bot token, because the token is part of the API URL.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Protocol

from registration_watcher.constants import (
    HEADER_CONTENT_TYPE,
    HTTP_POST_METHOD,
    JSON_CONTENT_TYPE,
    TELEGRAM_API_BASE_URL,
    TELEGRAM_FIELD_CHAT_IDENTIFIER,
    TELEGRAM_FIELD_DISABLE_NOTIFICATION,
    TELEGRAM_FIELD_OK,
    TELEGRAM_FIELD_TEXT,
    TELEGRAM_MAXIMUM_MESSAGE_LENGTH,
    TELEGRAM_REQUEST_TIMEOUT_SECONDS,
    TELEGRAM_SEND_METHOD_PATH,
    TEXT_ENCODING,
)
from registration_watcher.errors import NotificationError


# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


class Notifier(Protocol):
    def send_text(self, message_text: str, silent: bool = False) -> None:
        """Deliver a text message or raise NotificationError. A silent message makes no sound."""


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_identifier: str) -> None:
        if not bot_token or not chat_identifier:
            raise NotificationError("Telegram credentials are missing.")
        self._send_message_url = f"{TELEGRAM_API_BASE_URL}/bot{bot_token}/{TELEGRAM_SEND_METHOD_PATH}"
        self._chat_identifier = chat_identifier

    def send_text(self, message_text: str, silent: bool = False) -> None:
        if not isinstance(message_text, str) or not message_text.strip():
            raise NotificationError("Cannot send an empty message.")
        request_fields = {
            TELEGRAM_FIELD_CHAT_IDENTIFIER: self._chat_identifier,
            TELEGRAM_FIELD_TEXT: message_text[:TELEGRAM_MAXIMUM_MESSAGE_LENGTH],
        }
        if silent:
            request_fields[TELEGRAM_FIELD_DISABLE_NOTIFICATION] = True
        request_body = json.dumps(request_fields).encode(TEXT_ENCODING)
        http_request = urllib.request.Request(
            self._send_message_url,
            data=request_body,
            headers={HEADER_CONTENT_TYPE: JSON_CONTENT_TYPE},
            method=HTTP_POST_METHOD,
        )
        LOGGER.info("Sending a Telegram message.")
        response_payload = self._perform_request(http_request)
        if not (isinstance(response_payload, dict) and response_payload.get(TELEGRAM_FIELD_OK) is True):
            raise NotificationError("Telegram did not accept the message.")
        LOGGER.info("Telegram message delivered.")

    @staticmethod
    def _perform_request(http_request: urllib.request.Request) -> object:
        try:
            with urllib.request.urlopen(http_request, timeout=TELEGRAM_REQUEST_TIMEOUT_SECONDS) as http_response:
                return json.loads(http_response.read().decode(TEXT_ENCODING))
        except urllib.error.HTTPError as http_error:
            # "from None" hides the original error, which could carry the secret URL.
            raise NotificationError(f"Telegram rejected the request (HTTP {http_error.code}).") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError):
            raise NotificationError("Could not reach Telegram or read its answer.") from None
