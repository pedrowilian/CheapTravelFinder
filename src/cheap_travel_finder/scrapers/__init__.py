"""Airline scraper modules.

Provides a pre-configured :class:`ScraperRegistry` with the built-in
GoogleFlightsScraper registered and ready to use.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from cheap_travel_finder.scrapers.google_flights import GoogleFlightsScraper

if TYPE_CHECKING:
    from cheap_travel_finder.registry import ScraperRegistry

logger = logging.getLogger(__name__)


def get_default_registry() -> ScraperRegistry:
    """Create and return a ScraperRegistry pre-loaded with all built-in scrapers.

    Returns:
        A :class:`ScraperRegistry` with GoogleFlightsScraper registered.
    """
    from cheap_travel_finder.registry import ScraperRegistry

    registry = ScraperRegistry()
    registry.register(GoogleFlightsScraper)
    scraper_count = len(registry.get_all_scrapers())
    logger.info("Default scraper registry created with %d scrapers", scraper_count)
    return registry


__all__ = [
    "GoogleFlightsScraper",
    "get_default_registry",
]
