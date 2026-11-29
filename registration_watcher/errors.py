"""Typed errors. Technical details stay in these messages and in the developer log only."""


class WatcherError(Exception):
    """Base class for every expected error of the watcher."""


class ConfigurationError(WatcherError):
    """A setting is missing or invalid."""


class PageFetchError(WatcherError):
    """The page could not be loaded or rendered."""


class InvalidPageContentError(WatcherError):
    """The page content is not usable text."""


class NotificationError(WatcherError):
    """An alert could not be delivered."""


class MessageCatalogError(WatcherError):
    """A user-facing message is missing or badly formed."""


class StateValidationError(WatcherError):
    """The watcher state has an invalid shape or value."""


class StatePersistenceError(WatcherError):
    """The watcher state could not be written to disk."""


class BaselineError(WatcherError):
    """The first check cannot be used as a reference. This error is fatal."""
