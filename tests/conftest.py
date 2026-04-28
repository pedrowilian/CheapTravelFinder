"""Shared test fixtures for CheapTravelFinder."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from cheap_travel_finder.config import EnvConfig, RouteConfig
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
    """A known PriceRecord instance with V2 optional fields populated."""
    return PriceRecord(
        airline="GF",
        airline_name="LATAM",
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        price=Decimal("450.00"),
        currency="USD",
        scraped_at=datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC),
        stops=1,
        duration="12 hr 30 min",
        departure_time="6:30 AM",
        arrival_time="7:00 PM",
    )


@pytest.fixture()
def sample_price_record_legacy() -> PriceRecord:
    """A PriceRecord without optional fields for backward compatibility testing."""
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
        airlines=["GF"],
    )


# ---------------------------------------------------------------------------
# Mock scraper classes
# ---------------------------------------------------------------------------


class MockGoogleFlightsScraper(BaseScraper):
    """Mock scraper that returns canned Google Flights PriceRecords."""

    @property
    def airline_name(self) -> str:
        return "Google Flights"

    @property
    def airline_code(self) -> str:
        return "GF"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        now = datetime.now(tz=UTC)
        return [
            PriceRecord(
                airline=self.airline_code,
                airline_name="LATAM",
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=Decimal("450.00"),
                currency="USD",
                scraped_at=now,
                stops=1,
                duration="12 hr 30 min",
                departure_time="6:30 AM",
                arrival_time="7:00 PM",
            ),
            PriceRecord(
                airline=self.airline_code,
                airline_name="Avianca",
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=Decimal("520.00"),
                currency="USD",
                scraped_at=now,
                stops=0,
                duration="8 hr 15 min",
                departure_time="10:00 AM",
                arrival_time="6:15 PM",
            ),
        ]


class MockFailingScraper(BaseScraper):
    """Mock scraper that always raises an exception."""

    @property
    def airline_name(self) -> str:
        return "FailAir"

    @property
    def airline_code(self) -> str:
        return "FA"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        msg = "Simulated scraper failure"
        raise RuntimeError(msg)


@pytest.fixture()
def mock_scraper_class() -> type[BaseScraper]:
    """A concrete BaseScraper subclass that returns canned data (list[PriceRecord])."""
    return MockGoogleFlightsScraper


@pytest.fixture()
def mock_google_flights_scraper() -> MockGoogleFlightsScraper:
    """A mock GoogleFlightsScraper instance returning canned data."""
    return MockGoogleFlightsScraper()


# ---------------------------------------------------------------------------
# Email fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def env_config_with_email() -> EnvConfig:
    """EnvConfig with email credentials set for testing."""
    return EnvConfig(
        log_level="INFO",
        gmail_address="test@gmail.com",
        gmail_app_password="fake-app-password",
        email_recipients=["user1@gmail.com", "user2@gmail.com"],
    )


@pytest.fixture()
def email_notifier(env_config_with_email: EnvConfig) -> object:
    """An EmailNotifier with mocked SMTP for testing."""
    from cheap_travel_finder.email_notifier import EmailNotifier

    notifier = EmailNotifier(env_config_with_email)
    return notifier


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

    Contains 5 records over 5 days with varying prices for GRU→SJO,
    including V2 optional fields.
    """
    store = PriceStore(tmp_path / "populated_data")
    base_time = datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)

    records = [
        PriceRecord(
            airline="GF",
            airline_name="LATAM",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("450.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=4),
            stops=1,
            duration="12 hr 30 min",
            departure_time="6:30 AM",
            arrival_time="7:00 PM",
        ),
        PriceRecord(
            airline="GF",
            airline_name="LATAM",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("420.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=3),
            stops=0,
            duration="8 hr 15 min",
            departure_time="10:00 AM",
            arrival_time="6:15 PM",
        ),
        PriceRecord(
            airline="GF",
            airline_name="Avianca",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("500.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=2),
            stops=1,
            duration="10 hr 45 min",
            departure_time="8:00 AM",
            arrival_time="6:45 PM",
        ),
        PriceRecord(
            airline="GF",
            airline_name="LATAM",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("480.00"),
            currency="USD",
            scraped_at=base_time - timedelta(days=1),
            stops=0,
            duration="8 hr 15 min",
            departure_time="10:00 AM",
            arrival_time="6:15 PM",
        ),
        PriceRecord(
            airline="GF",
            airline_name="Avianca",
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            price=Decimal("510.00"),
            currency="USD",
            scraped_at=base_time,
            stops=1,
            duration="10 hr 45 min",
            departure_time="8:00 AM",
            arrival_time="6:45 PM",
        ),
    ]

    for record in records:
        store.store(record)

    return store
