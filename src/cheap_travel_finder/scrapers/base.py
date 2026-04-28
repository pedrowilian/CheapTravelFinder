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
    - ``scrape(route)`` async method: scrape prices for a route.

    Optional lifecycle hooks ``setup()`` and ``teardown()`` can be overridden
    to acquire and release resources (e.g. browser contexts).
    """

    @property
    @abstractmethod
    def airline_name(self) -> str:
        """Human-readable airline name (e.g., 'Google Flights')."""
        ...

    @property
    @abstractmethod
    def airline_code(self) -> str:
        """Short code for the airline (e.g., 'GF')."""
        ...

    @abstractmethod
    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        """Scrape prices for the given route.

        Args:
            route: The route configuration to scrape.

        Returns:
            A list of PriceRecords (one or more).

        Raises:
            ScraperError: If prices cannot be retrieved.
        """
        ...

    async def setup(self) -> None:  # noqa: B027
        """Optional hook called once before scraping begins."""

    async def teardown(self) -> None:  # noqa: B027
        """Optional hook called after all scraping is done."""
