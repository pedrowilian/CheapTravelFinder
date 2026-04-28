"""Abstract base class for airline scrapers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cheap_travel_finder.config import RouteConfig
    from cheap_travel_finder.models import PriceRecord


class BaseScraper(ABC):
    """Abstract base class that all airline scrapers must implement.

    Subclasses must provide concrete implementations for:
    - ``airline_name`` property: human-readable airline name.
    - ``airline_code`` property: short airline identifier (e.g. IATA code).
    - ``scrape(route)`` async method: scrape the cheapest price for a route.

    Optional lifecycle hooks ``setup()`` and ``teardown()`` can be overridden
    to acquire and release resources (e.g. browser contexts).
    """

    @property
    @abstractmethod
    def airline_name(self) -> str:
        """Human-readable airline name (e.g., 'Avianca')."""
        ...

    @property
    @abstractmethod
    def airline_code(self) -> str:
        """Short code for the airline (e.g., 'AV')."""
        ...

    @abstractmethod
    async def scrape(self, route: RouteConfig) -> PriceRecord:
        """Scrape the cheapest price for the given route.

        Args:
            route: The route configuration to scrape.

        Returns:
            A PriceRecord with the scraped price data.

        Raises:
            ScraperError: If the price cannot be retrieved.
        """
        ...

    async def setup(self) -> None:  # noqa: B027
        """Optional hook called once before scraping begins."""

    async def teardown(self) -> None:  # noqa: B027
        """Optional hook called after all scraping is done."""
