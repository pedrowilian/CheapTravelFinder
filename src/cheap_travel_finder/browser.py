"""Playwright browser pool management for CheapTravelFinder.

.. deprecated:: 0.2.0
    This module is deprecated and will be removed in a future version.
    V2 uses the ``fast-flights`` library via :class:`GoogleFlightsScraper`
    which does not require a browser. This file is kept for reference only.
"""

from __future__ import annotations

import logging
from types import TracebackType
from typing import Any

from playwright.async_api import Browser, BrowserContext, async_playwright

from cheap_travel_finder.config import EnvConfig

logger = logging.getLogger(__name__)

# Timeouts (milliseconds)
PAGE_LOAD_TIMEOUT_MS = 30_000
RESULTS_TIMEOUT_MS = 60_000


class BrowserPool:
    """Async context manager for Playwright browser lifecycle.

    Launches a headless Chromium instance, creates a browser context with
    optional proxy configuration, and ensures clean shutdown on exit.

    Usage::

        async with BrowserPool(env_config) as pool:
            page = await pool.new_page()
            await page.goto("https://example.com")
    """

    def __init__(self, env: EnvConfig | None = None) -> None:
        self._env = env
        self._playwright_ctx: Any = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def __aenter__(self) -> BrowserPool:
        """Launch headless Chromium and create a browser context."""
        logger.info("Launching headless Chromium browser")

        self._playwright_ctx = async_playwright()
        playwright = await self._playwright_ctx.__aenter__()

        launch_kwargs: dict[str, Any] = {"headless": True}

        # Apply proxy configuration if provided
        proxy_url = self._env.proxy_url if self._env else None
        if proxy_url:
            launch_kwargs["proxy"] = {"server": proxy_url}
            logger.info("Using proxy: %s", proxy_url)

        self._browser = await playwright.chromium.launch(**launch_kwargs)

        # Create a browser context with reasonable defaults
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
        )
        self._context.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)
        self._context.set_default_navigation_timeout(PAGE_LOAD_TIMEOUT_MS)

        logger.info("Browser pool ready")
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Close browser context, browser, and Playwright."""
        logger.info("Shutting down browser pool")

        if self._context:
            await self._context.close()
            self._context = None

        if self._browser:
            await self._browser.close()
            self._browser = None

        if self._playwright_ctx:
            await self._playwright_ctx.__aexit__(exc_type, exc_val, exc_tb)
            self._playwright_ctx = None

        logger.info("Browser pool shut down")

    @property
    def context(self) -> BrowserContext:
        """Return the active browser context.

        Raises:
            RuntimeError: If the pool has not been entered via ``async with``.
        """
        if self._context is None:
            msg = "BrowserPool is not active. Use 'async with BrowserPool(...) as pool:'"
            raise RuntimeError(msg)
        return self._context

    async def new_page(self) -> object:
        """Create a new page in the browser context.

        Returns:
            A Playwright Page object.

        Raises:
            RuntimeError: If the pool has not been entered via ``async with``.
        """
        return await self.context.new_page()
