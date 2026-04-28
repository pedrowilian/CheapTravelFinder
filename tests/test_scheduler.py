"""Tests for the scraping scheduler module."""

from __future__ import annotations

import logging
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from cheap_travel_finder.config import AppConfig, EnvConfig, RouteConfig
from cheap_travel_finder.models import PriceRecord, ScraperError
from cheap_travel_finder.registry import ScraperRegistry
from cheap_travel_finder.scheduler import ScrapingScheduler
from cheap_travel_finder.scrapers.base import BaseScraper
from cheap_travel_finder.store import PriceStore

# ---------------------------------------------------------------------------
# Helper scrapers for testing
# ---------------------------------------------------------------------------


def _make_record(airline: str, airline_name: str, route: RouteConfig) -> PriceRecord:
    """Create a deterministic PriceRecord for a given airline and route."""
    return PriceRecord(
        airline=airline,
        airline_name=airline_name,
        origin=route.origin,
        destination=route.destination,
        outbound_date=route.outbound_date,
        return_date=route.return_date,
        price=Decimal("100.00"),
        currency="USD",
        scraped_at=datetime.now(tz=UTC),
    )


class SuccessScraper(BaseScraper):
    """A scraper that always succeeds."""

    @property
    def airline_name(self) -> str:
        return "SuccessAir"

    @property
    def airline_code(self) -> str:
        return "SA"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        return [_make_record(self.airline_code, self.airline_name, route)]


class FailScraper(BaseScraper):
    """A scraper that always raises ScraperError."""

    @property
    def airline_name(self) -> str:
        return "FailAir"

    @property
    def airline_code(self) -> str:
        return "FA"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        raise ScraperError(
            airline=self.airline_code,
            route=route,
            message="simulated failure",
        )


class SetupFailScraper(BaseScraper):
    """A scraper whose setup() raises an error."""

    @property
    def airline_name(self) -> str:
        return "SetupFailAir"

    @property
    def airline_code(self) -> str:
        return "SF"

    async def setup(self) -> None:
        raise RuntimeError("setup boom")

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        return [_make_record(self.airline_code, self.airline_name, route)]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def sample_route() -> RouteConfig:
    return RouteConfig(
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        airlines=["SA"],
    )


@pytest.fixture()
def multi_airline_route() -> RouteConfig:
    return RouteConfig(
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        airlines=["SA", "FA"],
    )


@pytest.fixture()
def app_config(sample_route: RouteConfig) -> AppConfig:
    return AppConfig(routes=[sample_route])


@pytest.fixture()
def env_config(tmp_path: Path) -> EnvConfig:
    return EnvConfig(
        log_level="DEBUG",
        data_dir=str(tmp_path / "data"),
        log_dir=str(tmp_path / "logs"),
    )


@pytest.fixture()
def price_store(tmp_path: Path) -> PriceStore:
    return PriceStore(data_dir=tmp_path / "data")


@pytest.fixture()
def success_registry() -> ScraperRegistry:
    registry = ScraperRegistry()
    registry.register(SuccessScraper)
    return registry


@pytest.fixture()
def fail_registry() -> ScraperRegistry:
    registry = ScraperRegistry()
    registry.register(FailScraper)
    return registry


@pytest.fixture()
def mixed_registry() -> ScraperRegistry:
    registry = ScraperRegistry()
    registry.register(SuccessScraper)
    registry.register(FailScraper)
    return registry


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestRunScrapingCycle:
    """Tests for ScrapingScheduler.run_scraping_cycle()."""

    async def test_successful_scrape_stores_record(
        self,
        app_config: AppConfig,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
    ) -> None:
        """A successful scrape produces a stored PriceRecord."""
        scheduler = ScrapingScheduler(app_config, env_config, success_registry, price_store)
        await scheduler.run_scraping_cycle()

        records = price_store.get_all()
        assert len(records) == 1
        assert records[0].airline == "SA"
        assert records[0].origin == "GRU"

    async def test_failed_scrape_logs_and_continues(
        self,
        env_config: EnvConfig,
        price_store: PriceStore,
        multi_airline_route: RouteConfig,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """A failing scraper is logged at ERROR and does not prevent other scrapers."""
        config = AppConfig(routes=[multi_airline_route])
        registry = ScraperRegistry()
        registry.register(SuccessScraper)
        registry.register(FailScraper)

        scheduler = ScrapingScheduler(config, env_config, registry, price_store)
        with caplog.at_level(logging.ERROR):
            await scheduler.run_scraping_cycle()

        # SuccessScraper should have stored a record despite FailScraper failing
        records = price_store.get_all()
        assert len(records) == 1
        assert records[0].airline == "SA"
        assert any("Scrape failed" in msg for msg in caplog.messages)

    async def test_all_scrapers_fail_logs_summary(
        self,
        env_config: EnvConfig,
        fail_registry: ScraperRegistry,
        price_store: PriceStore,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """When all scrapers fail, a summary is logged."""
        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["FA"],
        )
        config = AppConfig(routes=[route])
        scheduler = ScrapingScheduler(config, env_config, fail_registry, price_store)

        with caplog.at_level(logging.ERROR):
            await scheduler.run_scraping_cycle()

        records = price_store.get_all()
        assert len(records) == 0
        assert any("All" in msg and "failed" in msg for msg in caplog.messages)

    async def test_no_scrapers_for_route_logs_warning(
        self,
        env_config: EnvConfig,
        price_store: PriceStore,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """When no scrapers match a route, a warning is logged."""
        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["XX"],
        )
        config = AppConfig(routes=[route])
        registry = ScraperRegistry()
        scheduler = ScrapingScheduler(config, env_config, registry, price_store)

        with caplog.at_level(logging.WARNING):
            await scheduler.run_scraping_cycle()

        assert any("No scrapers available" in msg for msg in caplog.messages)

    async def test_setup_failure_is_caught(
        self,
        env_config: EnvConfig,
        price_store: PriceStore,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """A scraper whose setup() fails is logged and skipped."""
        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["SF"],
        )
        config = AppConfig(routes=[route])
        registry = ScraperRegistry()
        registry.register(SetupFailScraper)
        scheduler = ScrapingScheduler(config, env_config, registry, price_store)

        with caplog.at_level(logging.ERROR):
            await scheduler.run_scraping_cycle()

        records = price_store.get_all()
        assert len(records) == 0
        assert any("Scrape failed" in msg for msg in caplog.messages)

    async def test_logs_start_and_end_time(
        self,
        app_config: AppConfig,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """Scraping cycle logs both start and end timestamps."""
        scheduler = ScrapingScheduler(app_config, env_config, success_registry, price_store)

        with caplog.at_level(logging.INFO):
            await scheduler.run_scraping_cycle()

        assert any("Scraping cycle started" in msg for msg in caplog.messages)
        assert any("Scraping cycle finished" in msg for msg in caplog.messages)

    async def test_multiple_routes(
        self,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
    ) -> None:
        """Scraping cycle processes all configured routes."""
        routes = [
            RouteConfig(
                origin="GRU",
                destination="SJO",
                outbound_date=date(2025, 7, 24),
                return_date=date(2025, 8, 4),
                airlines=["SA"],
            ),
            RouteConfig(
                origin="EZE",
                destination="BOG",
                outbound_date=date(2025, 9, 1),
                return_date=date(2025, 9, 15),
                airlines=["SA"],
            ),
        ]
        config = AppConfig(routes=routes)
        scheduler = ScrapingScheduler(config, env_config, success_registry, price_store)
        await scheduler.run_scraping_cycle()

        records = price_store.get_all()
        assert len(records) == 2
        origins = {r.origin for r in records}
        assert origins == {"GRU", "EZE"}


class TestSchedulerLifecycle:
    """Tests for start/stop lifecycle."""

    def test_stop_without_start_is_safe(
        self,
        app_config: AppConfig,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
    ) -> None:
        """Calling stop() before start() does not raise."""
        scheduler = ScrapingScheduler(app_config, env_config, success_registry, price_store)
        scheduler.stop()  # Should not raise


class TestEmailIntegration:
    """Tests for email integration in the scheduler."""

    async def test_send_email_true_triggers_email_notifier(
        self,
        app_config: AppConfig,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
        mocker: object,
    ) -> None:
        """run_scraping_cycle with send_email=True calls _send_email_report."""
        from cheap_travel_finder.email_notifier import EmailNotifier

        mock_env = EnvConfig(
            log_level="DEBUG",
            data_dir=str(price_store._data_dir),
            gmail_address="test@gmail.com",
            gmail_app_password="fake-password",
            email_recipients=["user@gmail.com"],
        )
        notifier = EmailNotifier(mock_env)
        scheduler = ScrapingScheduler(
            app_config, env_config, success_registry, price_store,
            email_notifier=notifier,
        )
        # Mock the send_report method to avoid actual SMTP
        m = mocker  # type: ignore[assignment]
        mock_send = m.patch.object(notifier, "send_report")  # type: ignore[union-attr]

        await scheduler.run_scraping_cycle(send_email=True)

        mock_send.assert_called_once()

    async def test_send_email_true_without_notifier_skips(
        self,
        app_config: AppConfig,
        env_config: EnvConfig,
        success_registry: ScraperRegistry,
        price_store: PriceStore,
    ) -> None:
        """run_scraping_cycle with send_email=True but no notifier does not crash."""
        scheduler = ScrapingScheduler(
            app_config, env_config, success_registry, price_store,
            email_notifier=None,
        )
        # Should not raise
        await scheduler.run_scraping_cycle(send_email=True)

    async def test_stores_multiple_records_from_single_scraper(
        self,
        env_config: EnvConfig,
        price_store: PriceStore,
    ) -> None:
        """Scheduler stores all records from a scraper returning multiple PriceRecords."""
        from tests.conftest import MockGoogleFlightsScraper

        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["GF"],
        )
        config = AppConfig(routes=[route])
        registry = ScraperRegistry()
        registry.register(MockGoogleFlightsScraper)

        scheduler = ScrapingScheduler(config, env_config, registry, price_store)
        await scheduler.run_scraping_cycle()

        records = price_store.get_all()
        # MockGoogleFlightsScraper returns 2 records per route
        assert len(records) == 2
