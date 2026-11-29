"""Message catalog: loads user-facing texts from locale files (internationalization)."""

from __future__ import annotations

import json
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from registration_watcher.constants import (
    LOCALE_FILE_SUFFIX,
    REQUIRED_MESSAGE_KEYS,
    TEXT_ENCODING,
)
from registration_watcher.errors import MessageCatalogError


class MessageCatalog:
    """Read-only set of message templates for one language."""

    def __init__(self, templates: Mapping[str, str]) -> None:
        missing_keys = REQUIRED_MESSAGE_KEYS - set(templates)
        if missing_keys:
            raise MessageCatalogError(f"Missing message keys: {sorted(missing_keys)}")
        # A read-only view makes accidental edits impossible.
        self._templates = MappingProxyType(dict(templates))

    @classmethod
    def load(cls, locales_directory: Path, language_code: str) -> "MessageCatalog":
        locale_path = locales_directory / f"{language_code}{LOCALE_FILE_SUFFIX}"
        try:
            raw_templates = json.loads(locale_path.read_text(encoding=TEXT_ENCODING))
        except (OSError, ValueError) as read_error:
            raise MessageCatalogError(f"Cannot read locale file {locale_path.name}.") from read_error
        if not isinstance(raw_templates, dict):
            raise MessageCatalogError("Locale file must contain a JSON object.")
        return cls(raw_templates)

    def render(self, message_key: str, **placeholder_values: object) -> str:
        template = self._templates.get(message_key)
        if template is None:
            raise MessageCatalogError(f"Unknown message key: {message_key}")
        try:
            return template.format(**placeholder_values)
        except (KeyError, IndexError) as format_error:
            raise MessageCatalogError(f"Bad placeholders for {message_key}.") from format_error
