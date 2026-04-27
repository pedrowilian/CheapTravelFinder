"""Scraper registry for managing airline scraper modules."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from cheap_travel_finder.scrapers.base import BaseScraper

if TYPE_CHECKING:
    from cheap_travel_finder.config import RouteConfig

logger = logging.getLogger(__name__)

_REQUIRED_PROPERTIES = ("airline_name", "airline_code")
_REQUIRED_METHODS = ("scrape", "setup", "teardown")


class ScraperRegistry:
    """Manages registration and lookup of airline scraper modules.

    Scrapers are registered by class and keyed by their ``airline_code``.
    The registry validates that each class properly implements the
    :class:`BaseScraper` interface before accepting it.
    """

    def __init__(self) -> None:
        self._scrapers: dict[str, type[BaseScraper]] = {}

    def register(self, scraper_class: type[BaseScraper]) -> None:
        """Register a scraper class after validating it implements BaseScraper.

        Args:
            scraper_class: A concrete subclass of :class:`BaseScraper`.

        Raises:
            TypeError: If *scraper_class* does not implement the BaseScraper interface.
            ValueError: If a scraper with the same airline_code is already registered.
        """
        self.validate_scraper(scraper_class)

        # Instantiate temporarily to read the airline_code property.
        instance = scraper_class()
        code = instance.airline_code

        if code in self._scrapers:
            existing = self._scrapers[code]
            logger.warning(
                "Scraper for airline_code '%s' already registered (%s). "
                "Skipping duplicate registration of %s.",
                code,
                existing.__name__,
                scraper_class.__name__,
            )
            raise ValueError(
                f"A scraper with airline_code '{code}' is already registered "
                f"({existing.__name__}). Cannot register {scraper_class.__name__}."
            )

        self._scrapers[code] = scraper_class
        logger.info(
            "Registered scraper %s (airline_code='%s')",
            scraper_class.__name__,
            code,
        )

    def get_scrapers_for_route(self, route: RouteConfig) -> list[BaseScraper]:
        """Return scraper instances for the airlines configured on a route.

        Only airlines that are both present in ``route.airlines`` *and*
        registered in this registry are returned.  Unknown airline codes
        are silently skipped (an empty list is valid).

        Args:
            route: The route configuration whose ``airlines`` list is consulted.

        Returns:
            A list of :class:`BaseScraper` instances, one per matching airline.
        """
        instances: list[BaseScraper] = []
        for code in route.airlines:
            scraper_class = self._scrapers.get(code)
            if scraper_class is not None:
                instances.append(scraper_class())
            else:
                logger.debug(
                    "No scraper registered for airline_code '%s' on route %s->%s",
                    code,
                    route.origin,
                    route.destination,
                )
        return instances

    def get_all_scrapers(self) -> dict[str, type[BaseScraper]]:
        """Return all registered scraper classes keyed by airline_code.

        Returns:
            A dictionary mapping airline codes to their scraper classes.
        """
        return dict(self._scrapers)

    def validate_scraper(self, scraper_class: type[BaseScraper]) -> bool:
        """Check that a class properly implements the BaseScraper interface.

        Validation checks:
        1. The class is a subclass of :class:`BaseScraper`.
        2. The class is not :class:`BaseScraper` itself (must be a concrete subclass).
        3. All required abstract properties and methods are present.

        Args:
            scraper_class: The class to validate.

        Returns:
            ``True`` if validation passes.

        Raises:
            TypeError: If the class does not satisfy the BaseScraper interface.
        """
        if not isinstance(scraper_class, type):
            raise TypeError(
                f"Expected a class, got {type(scraper_class).__name__}: {scraper_class!r}"
            )

        if not issubclass(scraper_class, BaseScraper):
            raise TypeError(
                f"{scraper_class.__name__} must be a subclass of BaseScraper."
            )

        if scraper_class is BaseScraper:
            raise TypeError("Cannot register the abstract BaseScraper class itself.")

        # Check that the class has overridden all required abstract members.
        missing: list[str] = []
        for prop in _REQUIRED_PROPERTIES:
            if not _has_concrete_member(scraper_class, prop):
                missing.append(f"property '{prop}'")

        for method in _REQUIRED_METHODS:
            if not _has_concrete_member(scraper_class, method):
                missing.append(f"method '{method}'")

        if missing:
            raise TypeError(
                f"{scraper_class.__name__} is missing required members: "
                f"{', '.join(missing)}."
            )

        return True


def _has_concrete_member(cls: type, name: str) -> bool:
    """Return True if *cls* has a concrete (non-abstract) member *name*."""
    member = getattr(cls, name, None)
    if member is None:
        return False
    # Abstract methods/properties are flagged by ABC.
    return not getattr(member, "__isabstractmethod__", False)
