"""Entry point: wires every component once (composition root) and starts the work."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading
from pathlib import Path
from typing import Optional, Sequence

from registration_watcher import constants
from registration_watcher.alive_notice import AliveNoticeSender
from registration_watcher.configuration import (
    WatcherConfiguration,
    build_configuration,
    read_environment_file,
)
from registration_watcher.cycle_heartbeat import CycleHeartbeat
from registration_watcher.diagnostic_report import build_diagnostic_report
from registration_watcher.errors import BaselineError, ConfigurationError, PageFetchError, WatcherError
from registration_watcher.messages import MessageCatalog
from registration_watcher.opening_reminder import OpeningReminder
from registration_watcher.page_fetcher import PageFetcher, PlaywrightPageFetcher
from registration_watcher.poll_schedule import PollSchedule
from registration_watcher.stall_watchdog import StallWatchdog
from registration_watcher.state_owner import WatcherStateOwner
from registration_watcher.telegram_notifier import TelegramNotifier
from registration_watcher.watcher import RegistrationWatcher
from registration_watcher.watcher_loop import run_monitoring_loop
from registration_watcher.logging_setup import configure_logging

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# A logger holds no business state, so a module-level logger is safe here.
LOGGER = logging.getLogger(__name__)


def main(argument_list: Optional[Sequence[str]] = None) -> int:
    arguments = _parse_arguments(argument_list)
    try:
        configuration = _load_configuration(require_telegram_credentials=not arguments.diagnose)
    except ConfigurationError as configuration_error:
        print(f"Configuration error: {configuration_error}", file=sys.stderr)
        return constants.EXIT_CODE_CONFIGURATION_ERROR

    page_fetcher = PlaywrightPageFetcher(configuration.target_url, configuration.user_agent)
    if arguments.diagnose:
        return _run_diagnosis(page_fetcher)
    configure_logging(configuration.log_file_path)
    return _run_watcher(configuration, page_fetcher)


def _parse_arguments(argument_list: Optional[Sequence[str]]) -> argparse.Namespace:
    argument_parser = argparse.ArgumentParser(description="Nuit du Hack Dakar registration watcher.")
    argument_parser.add_argument(
        constants.DIAGNOSE_FLAG,
        action="store_true",
        help=constants.DIAGNOSE_HELP_TEXT,
    )
    return argument_parser.parse_args(argument_list)


def _load_configuration(require_telegram_credentials: bool) -> WatcherConfiguration:
    file_values = read_environment_file(PROJECT_ROOT / constants.ENVIRONMENT_FILE_NAME)
    # Real environment variables win over the .env file.
    merged_settings = {**file_values, **os.environ}
    return build_configuration(merged_settings, require_telegram_credentials)


def _run_diagnosis(page_fetcher: PageFetcher) -> int:
    try:
        visible_text = page_fetcher.fetch_visible_text()
    except PageFetchError as fetch_error:
        print(f"Could not load the page: {fetch_error}", file=sys.stderr)
        return constants.EXIT_CODE_FATAL_ERROR
    print(build_diagnostic_report(visible_text))
    return constants.EXIT_CODE_SUCCESS


def _run_watcher(configuration: WatcherConfiguration, page_fetcher: PageFetcher) -> int:
    stop_event = threading.Event()
    try:
        message_catalog = MessageCatalog.load(
            PROJECT_ROOT / constants.LOCALES_DIRECTORY_NAME,
            configuration.language_code,
        )
        notifier = TelegramNotifier(configuration.telegram_bot_token, configuration.telegram_chat_identifier)
        # The state owner is created once here and shared by injection (SSOT).
        state_owner = WatcherStateOwner(configuration.state_file_path)
        watcher = RegistrationWatcher(
            page_fetcher, notifier, state_owner, message_catalog, configuration.target_url
        )
        # The heartbeat is created once here and shared by injection (SSOT).
        heartbeat = CycleHeartbeat()
        StallWatchdog(heartbeat, notifier, message_catalog, stop_event).start()
        AliveNoticeSender(
            heartbeat, notifier, message_catalog, stop_event, configuration.alive_notice_interval_seconds
        ).start()
        _start_opening_reminder_if_configured(configuration, notifier, message_catalog, stop_event)
        poll_schedule = PollSchedule(configuration.poll_interval_seconds, configuration.opening_time)
        run_monitoring_loop(watcher, poll_schedule, stop_event, heartbeat)
    except KeyboardInterrupt:
        LOGGER.info("Stopped by the user.")
        return constants.EXIT_CODE_SUCCESS
    except BaselineError:
        LOGGER.error("Start-up check failed: the page does not look as expected.")
        return constants.EXIT_CODE_FATAL_ERROR
    except WatcherError:
        LOGGER.exception("Fatal error while starting the watcher.")
        return constants.EXIT_CODE_FATAL_ERROR
    finally:
        stop_event.set()
    return constants.EXIT_CODE_SUCCESS


def _start_opening_reminder_if_configured(
    configuration: WatcherConfiguration,
    notifier: TelegramNotifier,
    message_catalog: MessageCatalog,
    stop_event: threading.Event,
) -> None:
    if configuration.opening_time is None:
        return
    LOGGER.info("Opening time is %s: fast checks and reminders are active around it.", configuration.opening_time)
    OpeningReminder(configuration.opening_time, notifier, message_catalog, stop_event).start()
