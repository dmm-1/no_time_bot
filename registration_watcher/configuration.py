"""Configuration: reads settings from environment values and validates them early."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Mapping, Optional

from registration_watcher import constants
from registration_watcher.errors import ConfigurationError


@dataclass(frozen=True)
class WatcherConfiguration:
    # The token is hidden from repr() so it can never leak into logs.
    telegram_bot_token: str = field(repr=False)
    telegram_chat_identifier: str
    target_url: str
    poll_interval_seconds: int
    state_file_path: Path
    log_file_path: Path
    language_code: str
    user_agent: str
    alive_notice_interval_seconds: int
    opening_time: Optional[datetime]


def read_environment_file(environment_file_path: Path) -> dict[str, str]:
    """Read simple KEY=VALUE lines. A missing file is allowed (returns nothing)."""
    if not environment_file_path.is_file():
        return {}
    values: dict[str, str] = {}
    file_text = environment_file_path.read_text(encoding=constants.TEXT_ENCODING_WITH_BOM)
    for raw_line in file_text.splitlines():
        parsed_pair = _parse_environment_line(raw_line)
        if parsed_pair is not None:
            values[parsed_pair[0]] = parsed_pair[1]
    return values


def _parse_environment_line(raw_line: str) -> Optional[tuple[str, str]]:
    stripped_line = raw_line.strip()
    is_comment = stripped_line.startswith(constants.ENVIRONMENT_COMMENT_PREFIX)
    has_assignment = constants.ENVIRONMENT_ASSIGNMENT_SEPARATOR in stripped_line
    if not stripped_line or is_comment or not has_assignment:
        return None
    key_text, value_text = stripped_line.split(constants.ENVIRONMENT_ASSIGNMENT_SEPARATOR, 1)
    cleaned_value = value_text.strip().strip(constants.ENVIRONMENT_QUOTE_CHARACTERS)
    return key_text.strip(), cleaned_value


def build_configuration(
    environment: Mapping[str, str],
    require_telegram_credentials: bool = True,
) -> WatcherConfiguration:
    """Validate raw settings and return an immutable configuration."""
    bot_token = environment.get(constants.ENVIRONMENT_TELEGRAM_BOT_TOKEN, "").strip()
    chat_identifier = environment.get(constants.ENVIRONMENT_TELEGRAM_CHAT_IDENTIFIER, "").strip()
    if require_telegram_credentials and not (bot_token and chat_identifier):
        raise ConfigurationError("Telegram bot token and chat identifier are required.")

    target_url = environment.get(constants.ENVIRONMENT_TARGET_URL, constants.DEFAULT_TARGET_URL).strip()
    if not target_url.startswith(constants.REQUIRED_URL_PREFIX):
        raise ConfigurationError("The target URL must use HTTPS.")

    return WatcherConfiguration(
        telegram_bot_token=bot_token,
        telegram_chat_identifier=chat_identifier,
        target_url=target_url,
        poll_interval_seconds=_parse_poll_interval(environment),
        state_file_path=Path(
            environment.get(constants.ENVIRONMENT_STATE_FILE_PATH, constants.DEFAULT_STATE_FILE_PATH)
        ),
        log_file_path=Path(
            environment.get(constants.ENVIRONMENT_LOG_FILE_PATH, constants.DEFAULT_LOG_FILE_PATH)
        ),
        language_code=environment.get(constants.ENVIRONMENT_LANGUAGE_CODE, constants.DEFAULT_LANGUAGE_CODE),
        user_agent=constants.DEFAULT_USER_AGENT,
        alive_notice_interval_seconds=_parse_alive_notice_interval(environment),
        opening_time=_parse_opening_time(environment),
    )


def _parse_poll_interval(environment: Mapping[str, str]) -> int:
    raw_interval = environment.get(
        constants.ENVIRONMENT_POLL_INTERVAL_SECONDS,
        str(constants.DEFAULT_POLL_INTERVAL_SECONDS),
    )
    try:
        interval_seconds = int(raw_interval)
    except ValueError as parse_error:
        raise ConfigurationError("The poll interval must be a whole number.") from parse_error
    # A lower limit keeps the load on the organizers' server polite.
    if interval_seconds < constants.MINIMUM_POLL_INTERVAL_SECONDS:
        raise ConfigurationError(
            f"The poll interval must be at least {constants.MINIMUM_POLL_INTERVAL_SECONDS} seconds."
        )
    return interval_seconds


def _parse_alive_notice_interval(environment: Mapping[str, str]) -> int:
    raw_hours = environment.get(
        constants.ENVIRONMENT_ALIVE_NOTICE_INTERVAL_HOURS,
        str(constants.DEFAULT_ALIVE_NOTICE_INTERVAL_HOURS),
    )
    try:
        interval_hours = int(raw_hours)
    except ValueError as parse_error:
        raise ConfigurationError("The alive notice interval must be a whole number of hours.") from parse_error
    is_in_range = (
        constants.MINIMUM_ALIVE_NOTICE_INTERVAL_HOURS
        <= interval_hours
        <= constants.MAXIMUM_ALIVE_NOTICE_INTERVAL_HOURS
    )
    if not is_in_range:
        raise ConfigurationError(
            f"The alive notice interval must be between {constants.MINIMUM_ALIVE_NOTICE_INTERVAL_HOURS} "
            f"and {constants.MAXIMUM_ALIVE_NOTICE_INTERVAL_HOURS} hours."
        )
    return interval_hours * constants.SECONDS_PER_HOUR


def _parse_opening_time(environment: Mapping[str, str]) -> Optional[datetime]:
    raw_opening_time = environment.get(constants.ENVIRONMENT_OPENING_TIME, "").strip()
    if not raw_opening_time:
        return None
    error_message = "OPENING_TIME must look like 2026-11-30T09:00:00+00:00 (date, time and UTC offset)."
    try:
        opening_time = datetime.fromisoformat(raw_opening_time)
    except ValueError as parse_error:
        raise ConfigurationError(error_message) from parse_error
    # A time without offset would silently depend on the computer's clock zone.
    if opening_time.utcoffset() is None:
        raise ConfigurationError(error_message)
    return opening_time
