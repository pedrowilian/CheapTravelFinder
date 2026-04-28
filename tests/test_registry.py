"""Unit tests for the ScraperRegistry and BaseScraper interface."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from cheap_travel_finder.config import RouteConfig
from cheap_travel_finder.models import PriceRecord
from cheap_travel_finder.registry import ScraperRegistry
from cheap_travel_finder.scrapers.base import BaseScraper

# ---------------------------------------------------------------------------
# Helpers: concrete scraper stubs for testing
# ---------------------------------------------------------------------------


class _StubAvianca(BaseScraper):
    """Minimal concrete scraper for testing."""

    @property
    def airline_name(self) -> str:
        return "Avianca"

    @property
    def airline_code(self) -> str:
        return "AV"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        return [
            PriceRecord(
                airline=self.airline_code,
                airline_name=self.airline_name,
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=Decimal("100.00"),
                currency="USD",
                scraped_at="2025-01-01T00:00:00Z",
            )
        ]


class _StubCopa(BaseScraper):
    """Another minimal concrete scraper for testing."""

    @property
    def airline_name(self) -> str:
        return "Copa Airlines"

    @property
    def airline_code(self) -> str:
        return "CM"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        return [
            PriceRecord(
                airline=self.airline_code,
                airline_name=self.airline_name,
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=Decimal("200.00"),
                currency="USD",
                scraped_at="2025-01-01T00:00:00Z",
            )
        ]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def registry() -> ScraperRegistry:
    """Return a fresh, empty ScraperRegistry."""
    return ScraperRegistry()


@pytest.fixture()
def sample_route() -> RouteConfig:
    """Return a sample RouteConfig for testing."""
    return RouteConfig(
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        airlines=["AV", "CM"],
    )


# ---------------------------------------------------------------------------
# Tests: valid registration
# ---------------------------------------------------------------------------


class TestRegisterValidScraper:
    """Tests for registering valid scraper classes."""

    def test_register_valid_scraper_class(self, registry: ScraperRegistry) -> None:
        """A concrete BaseScraper subclass should register without error."""
        registry.register(_StubAvianca)

        all_scrapers = registry.get_all_scrapers()
        assert "AV" in all_scrapers
        assert all_scrapers["AV"] is _StubAvianca

    def test_register_multiple_scrapers(self, registry: ScraperRegistry) -> None:
        """Multiple distinct scrapers should coexist in the registry."""
        registry.register(_StubAvianca)
        registry.register(_StubCopa)

        all_scrapers = registry.get_all_scrapers()
        assert len(all_scrapers) == 2
        assert "AV" in all_scrapers
        assert "CM" in all_scrapers


# ---------------------------------------------------------------------------
# Tests: invalid registration
# ---------------------------------------------------------------------------


class TestRegisterInvalidScraper:
    """Tests for rejecting invalid scraper classes."""

    def test_register_non_class_raises_type_error(
        self, registry: ScraperRegistry
    ) -> None:
        """Passing a non-class object should raise TypeError."""
        with pytest.raises(TypeError, match="Expected a class"):
            registry.register("not a class")  # type: ignore[arg-type]

    def test_register_non_subclass_raises_type_error(
        self, registry: ScraperRegistry
    ) -> None:
        """A class that does not extend BaseScraper should be rejected."""

        class NotAScraper:
            pass

        with pytest.raises(TypeError, match="must be a subclass of BaseScraper"):
            registry.register(NotAScraper)  # type: ignore[arg-type]

    def test_register_abstract_base_raises_type_error(
        self, registry: ScraperRegistry
    ) -> None:
        """Registering BaseScraper itself should be rejected."""
        with pytest.raises(TypeError, match="Cannot register the abstract BaseScraper"):
            registry.register(BaseScraper)  # type: ignore[arg-type]

    def test_register_incomplete_subclass_raises_type_error(
        self, registry: ScraperRegistry
    ) -> None:
        """A subclass missing required abstract members should be rejected."""

        # Only implement airline_name — missing airline_code and scrape
        class IncompleteScraper(BaseScraper):
            @property
            def airline_name(self) -> str:
                return "Incomplete"

        with pytest.raises(TypeError, match="missing required members"):
            registry.register(IncompleteScraper)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Tests: duplicate registration
# ---------------------------------------------------------------------------


class TestDuplicateRegistration:
    """Tests for duplicate airline_code registration handling."""

    def test_duplicate_registration_raises_value_error(
        self, registry: ScraperRegistry
    ) -> None:
        """Registering two scrapers with the same airline_code should raise ValueError."""
        registry.register(_StubAvianca)

        class _AnotherAV(BaseScraper):
            @property
            def airline_name(self) -> str:
                return "Another Avianca"

            @property
            def airline_code(self) -> str:
                return "AV"

            async def scrape(self, route: RouteConfig) -> list[PriceRecord]:  # pragma: no cover
                raise NotImplementedError

        with pytest.raises(ValueError, match="already registered"):
            registry.register(_AnotherAV)

    def test_duplicate_registration_keeps_original(
        self, registry: ScraperRegistry
    ) -> None:
        """After a failed duplicate registration the original scraper remains."""
        registry.register(_StubAvianca)

        class _DuplicateAV(BaseScraper):
            @property
            def airline_name(self) -> str:
                return "Duplicate"

            @property
            def airline_code(self) -> str:
                return "AV"

            async def scrape(self, route: RouteConfig) -> list[PriceRecord]:  # pragma: no cover
                raise NotImplementedError

        with pytest.raises(ValueError):
            registry.register(_DuplicateAV)

        # Original is still there
        assert registry.get_all_scrapers()["AV"] is _StubAvianca


# ---------------------------------------------------------------------------
# Tests: get_scrapers_for_route
# ---------------------------------------------------------------------------


class TestGetScrapersForRoute:
    """Tests for retrieving scraper instances for a route."""

    def test_returns_instances_for_matching_airlines(
        self, registry: ScraperRegistry, sample_route: RouteConfig
    ) -> None:
        """Should return scraper instances for airlines listed on the route."""
        registry.register(_StubAvianca)
        registry.register(_StubCopa)

        scrapers = registry.get_scrapers_for_route(sample_route)
        assert len(scrapers) == 2
        codes = {s.airline_code for s in scrapers}
        assert codes == {"AV", "CM"}

    def test_returns_empty_for_unknown_airline_code(
        self, registry: ScraperRegistry
    ) -> None:
        """A route with only unregistered airline codes should yield an empty list."""
        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["XX"],
        )
        scrapers = registry.get_scrapers_for_route(route)
        assert scrapers == []

    def test_partial_match_returns_only_registered(
        self, registry: ScraperRegistry
    ) -> None:
        """If only some airlines on a route are registered, return only those."""
        registry.register(_StubAvianca)

        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["AV", "XX"],
        )
        scrapers = registry.get_scrapers_for_route(route)
        assert len(scrapers) == 1
        assert scrapers[0].airline_code == "AV"

    def test_returns_fresh_instances(
        self, registry: ScraperRegistry, sample_route: RouteConfig
    ) -> None:
        """Each call should return new scraper instances."""
        registry.register(_StubAvianca)

        first = registry.get_scrapers_for_route(sample_route)
        second = registry.get_scrapers_for_route(sample_route)
        assert first[0] is not second[0]


# ---------------------------------------------------------------------------
# Tests: get_all_scrapers
# ---------------------------------------------------------------------------


class TestGetAllScrapers:
    """Tests for retrieving all registered scrapers."""

    def test_empty_registry_returns_empty_dict(
        self, registry: ScraperRegistry
    ) -> None:
        """An empty registry should return an empty dict."""
        assert registry.get_all_scrapers() == {}

    def test_returns_copy_not_internal_dict(
        self, registry: ScraperRegistry
    ) -> None:
        """get_all_scrapers should return a copy so mutations don't affect the registry."""
        registry.register(_StubAvianca)
        all_scrapers = registry.get_all_scrapers()
        all_scrapers.clear()

        # Internal state should be unaffected
        assert "AV" in registry.get_all_scrapers()


# ---------------------------------------------------------------------------
# Tests: validate_scraper
# ---------------------------------------------------------------------------


class TestValidateScraper:
    """Tests for the validate_scraper method."""

    def test_valid_scraper_returns_true(self, registry: ScraperRegistry) -> None:
        """A fully implemented scraper should pass validation."""
        assert registry.validate_scraper(_StubAvianca) is True

    def test_invalid_class_raises_type_error(self, registry: ScraperRegistry) -> None:
        """A plain class should fail validation."""

        class Plain:
            pass

        with pytest.raises(TypeError):
            registry.validate_scraper(Plain)  # type: ignore[arg-type]


class TestGoogleFlightsRegistration:
    """Tests for GoogleFlightsScraper registration in the default registry."""

    def test_default_registry_has_google_flights(self) -> None:
        """The default registry should contain GoogleFlightsScraper."""
        from cheap_travel_finder.scrapers import get_default_registry
        from cheap_travel_finder.scrapers.google_flights import GoogleFlightsScraper

        registry = get_default_registry()
        all_scrapers = registry.get_all_scrapers()
        assert "GF" in all_scrapers
        assert all_scrapers["GF"] is GoogleFlightsScraper

    def test_google_flights_scraper_is_base_scraper_subclass(self) -> None:
        """GoogleFlightsScraper should be a subclass of BaseScraper."""
        from cheap_travel_finder.scrapers.google_flights import GoogleFlightsScraper

        assert issubclass(GoogleFlightsScraper, BaseScraper)
