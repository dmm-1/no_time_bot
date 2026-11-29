"""Logging setup: technical details go to a rotating developer log, never to the user."""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from registration_watcher.constants import (
    LOG_BACKUP_COUNT,
    LOG_FORMAT,
    LOG_MAXIMUM_BYTES,
    TEXT_ENCODING,
)


def configure_logging(log_file_path: Path) -> None:
    log_file_path.parent.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(LOG_FORMAT)
    file_handler = RotatingFileHandler(
        log_file_path,
        maxBytes=LOG_MAXIMUM_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding=TEXT_ENCODING,
    )
    console_handler = logging.StreamHandler(sys.stdout)
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)
    for handler in (file_handler, console_handler):
        handler.setFormatter(formatter)
        root_logger.addHandler(handler)
