"""Start one real Chrome process per session, through Playwright.

The browser can reach only this computer. It uses an empty temporary profile, never the
user's own.
"""

import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import BrowserContext, Playwright, sync_playwright

from browserpool.adapters.fixture import READY_SELECTOR

LOCAL_ONLY = "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"


def processes_using(folder: Path) -> list[str]:
    """Commands of running processes that were started with this profile folder."""
    listing = subprocess.run(
        ["/bin/ps", "-Ao", "command="], capture_output=True, text=True, check=True
    )
    return [line for line in listing.stdout.splitlines() if str(folder) in line]


class ChromeBrowser:
    def __init__(self, context: BrowserContext, folder: Path) -> None:
        self._context = context
        self._folder = folder

    def visit(self, url: str) -> None:
        page = self._context.pages[0]
        page.goto(url, wait_until="commit")
        page.wait_for_selector(READY_SELECTOR)

    def close(self) -> None:
        """Stop the browser and wait until all of its processes are gone."""
        self._context.close()
        give_up = time.monotonic() + 10
        while processes_using(self._folder):
            if time.monotonic() > give_up:
                raise RuntimeError("Chrome processes were still running 10 s after closing")
            time.sleep(0.01)


class ChromeFactory:
    def __init__(self, playwright: Playwright, channel: str) -> None:
        self._type = playwright.chromium
        self._channel = channel
        self.version = "unknown"

    def create(self, folder: Path) -> ChromeBrowser:
        context = self._type.launch_persistent_context(
            folder, channel=self._channel, headless=True, args=[LOCAL_ONLY], timeout=30_000
        )
        if context.browser is not None:
            self.version = context.browser.version
        return ChromeBrowser(context, folder)


@contextmanager
def chrome(channel: str = "chrome") -> Iterator[ChromeFactory]:
    with sync_playwright() as playwright:
        yield ChromeFactory(playwright, channel)
