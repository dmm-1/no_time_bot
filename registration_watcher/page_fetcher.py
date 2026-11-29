"""Page fetcher: renders the JavaScript page in a headless browser and returns visible text.

The target site builds its content with JavaScript, so a plain HTTP request
would only see an empty shell. Playwright is imported lazily so that unit tests
and the rest of the code do not need a browser.
"""

from __future__ import annotations

from typing import Protocol

from registration_watcher.constants import (
    BLOCKED_RESOURCE_TYPES,
    BROWSER_LOCALE,
    HTTP_ERROR_STATUS_THRESHOLD,
    PAGE_BODY_SELECTOR,
    PAGE_LOAD_STATE,
    PAGE_LOAD_TIMEOUT_MILLISECONDS,
    ROUTE_MATCH_ALL,
    ZONE_WAIT_TEXT,
    ZONE_WAIT_TIMEOUT_MILLISECONDS,
)
from registration_watcher.errors import PageFetchError


class PageFetcher(Protocol):
    def fetch_visible_text(self) -> str:
        """Return the text a visitor would see on the page."""


class PlaywrightPageFetcher:
    def __init__(self, target_url: str, user_agent: str) -> None:
        if not target_url or not user_agent:
            raise PageFetchError("The target URL and the user agent are required.")
        self._target_url = target_url
        self._user_agent = user_agent

    def fetch_visible_text(self) -> str:
        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import sync_playwright
        except ImportError as import_error:
            raise PageFetchError("Playwright is not installed.") from import_error

        try:
            with sync_playwright() as playwright_runtime:
                browser = playwright_runtime.chromium.launch(headless=True)
                try:
                    return self._read_page_text(browser)
                finally:
                    browser.close()
        except PlaywrightError as browser_error:
            raise PageFetchError("Browser rendering failed.") from browser_error

    def _read_page_text(self, browser) -> str:
        browser_context = browser.new_context(user_agent=self._user_agent, locale=BROWSER_LOCALE)
        page = browser_context.new_page()
        # Images, fonts and media are useless for text detection and slow the check.
        page.route(ROUTE_MATCH_ALL, self._block_heavy_resources)
        response = page.goto(
            self._target_url,
            wait_until=PAGE_LOAD_STATE,
            timeout=PAGE_LOAD_TIMEOUT_MILLISECONDS,
        )
        if response is None or response.status >= HTTP_ERROR_STATUS_THRESHOLD:
            raise PageFetchError("The server answered with an error status.")
        self._wait_for_registration_zone(page)
        return page.inner_text(PAGE_BODY_SELECTOR)

    @staticmethod
    def _block_heavy_resources(route) -> None:
        if route.request.resource_type in BLOCKED_RESOURCE_TYPES:
            route.abort()
        else:
            route.continue_()

    @staticmethod
    def _wait_for_registration_zone(page) -> None:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

        try:
            page.get_by_text(ZONE_WAIT_TEXT).first.wait_for(timeout=ZONE_WAIT_TIMEOUT_MILLISECONDS)
        except PlaywrightTimeoutError:
            # Not fatal here: the analyzer reports a missing zone, with its own confirmation rule.
            return
