"""Avianca airline scraper module.

.. deprecated:: 0.2.0
    This module is deprecated and will be removed in a future version.
    V2 uses :class:`GoogleFlightsScraper` (``fast-flights`` library) which
    returns all airlines — including Avianca — in a single Google Flights
    query without requiring a browser. This file is kept for reference only.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from playwright.async_api import Page
from playwright.async_api import TimeoutError as PlaywrightTimeout

from cheap_travel_finder.models import PriceRecord, ScraperError
from cheap_travel_finder.scrapers.base import BaseScraper

if TYPE_CHECKING:
    from cheap_travel_finder.config import RouteConfig

logger = logging.getLogger(__name__)

# Avianca flight search base URL
_AVIANCA_BASE_URL = "https://www.avianca.com/en/booking/select"

# Timeouts (milliseconds)
_PAGE_LOAD_TIMEOUT_MS = 30_000
_RESULTS_TIMEOUT_MS = 60_000


def _build_search_url(route: RouteConfig) -> str:
    """Build the Avianca flight search URL for a given route.

    Args:
        route: The route configuration with origin, destination, and dates.

    Returns:
        A fully-formed Avianca search URL.
    """
    origin = route.origin.upper()
    destination = route.destination.upper()
    outbound = route.outbound_date.isoformat()
    return_date = route.return_date.isoformat()

    return (
        f"{_AVIANCA_BASE_URL}"
        f"?origin1={origin}"
        f"&destination1={destination}"
        f"&departure1={outbound}"
        f"&origin2={destination}"
        f"&destination2={origin}"
        f"&departure2={return_date}"
        f"&adt=1&chd=0&inf=0"
        f"&currency=USD"
    )


def _parse_price(raw_text: str) -> Decimal:
    """Parse a price string into a Decimal value.

    Handles formats like "$450.00", "USD 450.00", "450,00", "1,234.56", etc.

    Args:
        raw_text: The raw price text extracted from the page.

    Returns:
        A Decimal representing the price.

    Raises:
        ValueError: If the price cannot be parsed.
    """
    # Remove currency symbols, letters, and whitespace
    cleaned = re.sub(r"[A-Za-z$€\s]", "", raw_text.strip())

    # Handle comma as thousands separator (e.g., "1,234.56")
    if "," in cleaned and "." in cleaned:
        # Determine which is the decimal separator (last one)
        last_comma = cleaned.rfind(",")
        last_dot = cleaned.rfind(".")
        if last_comma > last_dot:
            # Comma is decimal separator (European format): "1.234,56"
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # Dot is decimal separator (US format): "1,234.56"
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        # Could be thousands separator or decimal separator
        # If exactly 3 digits after comma, treat as thousands separator
        parts = cleaned.split(",")
        if len(parts) == 2 and len(parts[1]) == 3:
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(",", ".")

    try:
        price = Decimal(cleaned)
    except InvalidOperation as e:
        msg = f"Cannot parse price from: {raw_text!r} (cleaned: {cleaned!r})"
        raise ValueError(msg) from e

    if price <= 0:
        msg = f"Price must be positive, got: {price} from {raw_text!r}"
        raise ValueError(msg)

    return price


class AviancaScraper(BaseScraper):
    """Scraper for Avianca airline (https://www.avianca.com).

    Navigates to Avianca's flight search page, enters route details,
    waits for results, and extracts the cheapest available price.
    """

    @property
    def airline_name(self) -> str:
        """Human-readable airline name."""
        return "Avianca"

    @property
    def airline_code(self) -> str:
        """IATA airline code."""
        return "AV"

    async def scrape(self, route: RouteConfig) -> PriceRecord:
        """Scrape the cheapest price for the given route from Avianca.

        Args:
            route: The route configuration to scrape.

        Returns:
            A PriceRecord with the scraped price data.

        Raises:
            ScraperError: If the price cannot be retrieved due to timeout,
                missing elements, or price parsing failure.
        """
        from cheap_travel_finder.browser import BrowserPool

        search_url = _build_search_url(route)
        logger.info(
            "Scraping Avianca: %s -> %s (%s to %s)",
            route.origin,
            route.destination,
            route.outbound_date,
            route.return_date,
        )
        logger.debug("Avianca search URL: %s", search_url)

        async with BrowserPool() as pool:
            page: Page = await pool.new_page()  # type: ignore[assignment]

            try:
                # Navigate to the search results page
                await page.goto(search_url, timeout=_PAGE_LOAD_TIMEOUT_MS)
                logger.debug("Avianca page loaded, waiting for price elements")

                # Wait for price elements to appear on the page
                # Avianca typically renders prices in elements with specific data attributes
                # or CSS classes. We try multiple selectors for resilience.
                price_selectors = [
                    "[data-test='journey-price']",
                    ".price-amount",
                    ".journey-price",
                    "[class*='price'] [class*='amount']",
                    "[class*='Price'] [class*='Amount']",
                    ".flight-card-price",
                    "[data-testid*='price']",
                ]

                price_text: str | None = None
                for selector in price_selectors:
                    try:
                        element = await page.wait_for_selector(
                            selector, timeout=_RESULTS_TIMEOUT_MS
                        )
                        if element:
                            price_text = await element.text_content()
                            if price_text and re.search(r"\d", price_text):
                                logger.debug(
                                    "Found price element with selector %s: %s",
                                    selector,
                                    price_text,
                                )
                                break
                    except PlaywrightTimeout:
                        continue

                if not price_text:
                    raise ScraperError(
                        airline=self.airline_code,
                        route=route,
                        message="No price elements found on Avianca results page",
                    )

            except ScraperError:
                raise
            except PlaywrightTimeout as e:
                raise ScraperError(
                    airline=self.airline_code,
                    route=route,
                    message=f"Page load timeout after {_PAGE_LOAD_TIMEOUT_MS}ms",
                    original_error=e,
                ) from e
            except Exception as e:
                raise ScraperError(
                    airline=self.airline_code,
                    route=route,
                    message=f"Unexpected error during page navigation: {e}",
                    original_error=e,
                ) from e

        # Parse the price outside the browser context
        try:
            price = _parse_price(price_text)
        except ValueError as e:
            raise ScraperError(
                airline=self.airline_code,
                route=route,
                message=f"Failed to parse price from text: {price_text!r}",
                original_error=e,
            ) from e

        record = PriceRecord(
            airline=self.airline_code,
            airline_name=self.airline_name,
            origin=route.origin,
            destination=route.destination,
            outbound_date=route.outbound_date,
            return_date=route.return_date,
            price=price,
            currency="USD",
            scraped_at=datetime.now(UTC),
        )

        logger.info(
            "Avianca price for %s->%s: %s %s",
            route.origin,
            route.destination,
            record.currency,
            record.price,
        )
        return record
