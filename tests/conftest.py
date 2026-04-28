"""Shared test fixtures for CheapTravelFinder."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from cheap_travel_finder.config import RouteConfig
from cheap_travel_finder.models import PriceRecord
from cheap_travel_finder.scrapers.base import BaseScraper
from cheap_travel_finder.store import PriceStore

if TYPE_CHECKING:
    pass


# ---------------------------------------------------------------------------
# Directory fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def tmp_data_dir(tmp_path: Path) -> Path:
    """Temporary directory for PriceStore tests."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir


# ---------------------------------------------------------------------------
# Sample data fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_price_record() -> PriceRecord:
    """A known PriceRecord instance for deterministic tests."""
    return PriceRecord(
        airline="AV",
        airline_name="Avianca",
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        price=Decimal("450.00"),
        currency="USD",
        scraped_at=datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC),
    )


@pytest.fixture()
def sample_route_config() -> RouteConfig:
    """A known RouteConfig for route-based tests."""
    return RouteConfig(
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        airlines=["AV", "CM"],
    )


# ---------------------------------------------------------------------------
# Mock scraper classes
# ---------------------------------------------------------------------------


class MockAviancaScraper(BaseScraper):
    """Mock scraper that returns a canned Avianca PriceRecord."""

    @property
    def airline_name(self) -> str:
        return "Avianca"

    @property
    def airline_code(self) -> str:
        return "AV"

    async def scrape(self, route: RouteConfig) -> PriceRecord:
        return PriceRecord(
            airline=self.airline_code,
            airline_name=self.airline_name,
            origin=route.origin,
            destination=route.destination,
            outbound_date=route.outbound_date,
            return_date=route.return_date,
            price=Decimal("450.00"),
            currency="USD",
            scraped_at=datetime.now(tz=UTC),
        )


class MockCopaScraper(BaseScraper):
    """Mock scraper that returns a canned Copa PriceRecord."""

    @property
    def airline_name(self) -> str:
        return "Copa Airlines"

    @property
    def airline_code(self) -> str:
        return "CM"

    async def scrape(self, route: RouteConfig) -> PriceRecord:
        return PriceRecord(
            airline=self.airline_code,
            airline_name=self.airline_name,
            origin=route.origin,
            destination=route.destination,
            outbound_date=route.outbound_date,
            return_date=route.return_date,
            price=Decimal("520.00"),
            currency="USD",
            scraped_at=datetime.now(tz=UTC),
        )


class MockFailingScraper(BaseScraper):
    """Mock scraper that always raises an exception."""

    @property
    def airline_name(self) -> str:
        return "FailAir"

    @property
    def airline_code(self) -> str:
        return "FA"

    async def scrape(self, route: RouteConfig) -> PriceRecord:
        msg = "Simulated scraper failure"
        raise RuntimeError(msg)


@pytest.fixture()
def mock_scraper_class() -> type[BaseScraper]:
    """A concrete BaseScraper subclass that returns canned data."""
    return MockAviancaScraper


# ---------------------------------------------------------------------------
# Store fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def price_store(tmp_path: Path) -> PriceStore:
    """A PriceStore initialized with tmp_path."""
    return PriceStore(tmp_path / "store_data")


@pytest.fixture()
def populated_store(tmp_path: Path) -> PriceStore:
    """A PriceStore pre-loaded with sample records for reporter tests.

    Contains 5 records over 5 days with varying prices for GRU→SJO.
    """
    store = PriceStore(tmp_path / "populated_data")
    base_time = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)

    records = [
        PriceRecord(
            airline="AV",
            airline_name="Avianca",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("450.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=4),
        ),
        PriceRecord(
            airline="AV",
            airline_name="Avianca",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("420.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=3),
        ),
        PriceRecord(
            airline="CM",
            airline_name="Copa Airlines",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("500.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=2),
        ),
        PriceRecord(
            airline="AV",
            airline_name="Avianca",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("480.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=1),
        ),
        PriceRecord(
            airline="CM",
            airline_name="Copa Airlines",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("510.00"),
            currency="USD",
            scraped_at=base_time,
        ),
    ]

    for record in records:
        store.store(record)

    return store
