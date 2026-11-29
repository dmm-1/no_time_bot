"""Test helpers: fake collaborators and page text builders."""

from pathlib import Path
from typing import Union

from registration_watcher.constants import LOCALES_DIRECTORY_NAME
from registration_watcher.errors import NotificationError
from registration_watcher.messages import MessageCatalog

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TARGET_URL_FOR_TESTS = "https://example.test/register"


def build_closed_page_text() -> str:
    return (
        "Accueil Programme Choisissez votre inscription Thématiques BIENTÔT "
        "IA, cryptographie, forensic. Ouverture lundi 30 novembre à 9 h "
        "Compétition CTF COMPLET Une nuit de compétition. "
        "Inscriptions closes : toutes les places sont prises"
    )


def build_open_page_text() -> str:
    return (
        "Accueil Programme Choisissez votre inscription Thématiques "
        "OUVERT IA, cryptographie, forensic. S'inscrire maintenant "
        "Compétition CTF COMPLET Une nuit de compétition. "
        "Inscriptions closes : toutes les places sont prises"
    )


def build_zone_without_markers_text() -> str:
    return "Accueil Programme Choisissez votre inscription Thématiques OUVERT S'inscrire maintenant"


def build_page_without_zone_text() -> str:
    return "Accueil Programme Contact"


def load_real_message_catalog() -> MessageCatalog:
    return MessageCatalog.load(PROJECT_ROOT / LOCALES_DIRECTORY_NAME, "fr")


class FakePageFetcher:
    """Returns scripted outcomes: a text, or an exception to raise."""

    def __init__(self, outcomes: list[Union[str, Exception]]) -> None:
        self._outcomes = list(outcomes)

    def fetch_visible_text(self) -> str:
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class RecordingNotifier:
    """Remembers sent messages; can fail a chosen number of times first."""

    def __init__(self, failures_before_success: int = 0) -> None:
        self.sent_messages: list[str] = []
        self.silent_flags: list[bool] = []
        self._remaining_failures = failures_before_success

    def send_text(self, message_text: str, silent: bool = False) -> None:
        if self._remaining_failures > 0:
            self._remaining_failures -= 1
            raise NotificationError("Simulated delivery failure.")
        self.sent_messages.append(message_text)
        self.silent_flags.append(silent)
