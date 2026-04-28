"""Integration tests for CheapTravelFinder end-to-end flows.

These tests wire multiple real components together using mock scrapers
to avoid network calls.
"""

from __future__ import annotations

import os
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from click.testing import CliRunner

from cheap_travel_finder.config import AppConfig, RouteConfig
from cheap_travel_finder.models import PriceRecord
from cheap_travel_finder.registry import ScraperRegistry
from cheap_travel_finder.reporter import TrendReporter
from cheap_travel_finder.scrapers.base import BaseScraper
from cheap_travel_finder.store import PriceStore

# ---------------------------------------------------------------------------
# Mock scrapers for integration tests
# ---------------------------------------------------------------------------


class _IntegrationGoogleFlightsScraper(BaseScraper):
    """Mock GoogleFlights scraper for integration tests."""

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


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------


@pytest.mark.integration
class TestEndToEndScrapingFlow:
    """Test the full flow: config → registry → scrape → store → report."""

    async def test_full_scraping_cycle_stores_records_and_generates_report(
        self, tmp_path: Path
    ) -> None:
        """Load config, create registry with mock scraper, run a scraping cycle,
        verify the store has records, and generate a report."""
        # 1. Build config
        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["GF"],
        )
        config = AppConfig(routes=[route])

        # 2. Create registry with mock GoogleFlights scraper
        registry = ScraperRegistry()
        registry.register(_IntegrationGoogleFlightsScraper)

        # 3. Create store
        store = PriceStore(tmp_path / "data")

        # 4. Run a scraping cycle (inline, mimicking scheduler logic)
        for cfg_route in config.routes:
            scrapers = registry.get_scrapers_for_route(cfg_route)
            for scraper in scrapers:
                await scraper.setup()
                try:
                    records = await scraper.scrape(cfg_route)
                    for record in records:
                        store.store(record)
                finally:
                    await scraper.teardown()

        # 5. Verify store has records (GoogleFlights returns 2 per route)
        all_records = store.get_all()
        assert len(all_records) == 2

        airline_names = {r.airline_name for r in all_records}
        assert airline_names == {"LATAM", "Avianca"}

        for record in all_records:
            assert record.origin == "GRU"
            assert record.destination == "SJO"
            assert record.price > 0
            assert record.airline == "GF"

        # 6. Generate report
        reporter = TrendReporter(store)
        summary = reporter.summary(route)

        assert summary is not None
        assert summary.origin == "GRU"
        assert summary.destination == "SJO"
        assert summary.record_count == 2
        assert summary.min_price == Decimal("450.00")
        assert summary.max_price == Decimal("520.00")

    async def test_scraping_cycle_with_multiple_routes(self, tmp_path: Path) -> None:
        """Verify scraping works across multiple configured routes."""
        routes = [
            RouteConfig(
                origin="GRU",
                destination="SJO",
                outbound_date=date(2025, 7, 24),
                return_date=date(2025, 8, 4),
                airlines=["GF"],
            ),
            RouteConfig(
                origin="BOG",
                destination="MIA",
                outbound_date=date(2025, 9, 1),
                return_date=date(2025, 9, 15),
                airlines=["GF"],
            ),
        ]
        config = AppConfig(routes=routes)

        registry = ScraperRegistry()
        registry.register(_IntegrationGoogleFlightsScraper)

        store = PriceStore(tmp_path / "data")

        for cfg_route in config.routes:
            scrapers = registry.get_scrapers_for_route(cfg_route)
            for scraper in scrapers:
                await scraper.setup()
                try:
                    records = await scraper.scrape(cfg_route)
                    for record in records:
                        store.store(record)
                finally:
                    await scraper.teardown()

        all_records = store.get_all()
        # 2 records per route × 2 routes = 4
        assert len(all_records) == 4

        origins = {r.origin for r in all_records}
        assert origins == {"GRU", "BOG"}

    async def test_partial_failure_still_stores_successful_results(
        self, tmp_path: Path
    ) -> None:
        """When one scraper fails, the other's results are still stored."""

        class _FailingScraper(BaseScraper):
            @property
            def airline_name(self) -> str:
                return "FailAir"

            @property
            def airline_code(self) -> str:
                return "FA"

            async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
                msg = "Simulated failure"
                raise RuntimeError(msg)

        route = RouteConfig(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            airlines=["GF", "FA"],
        )
        config = AppConfig(routes=[route])

        registry = ScraperRegistry()
        registry.register(_IntegrationGoogleFlightsScraper)
        registry.register(_FailingScraper)

        store = PriceStore(tmp_path / "data")

        for cfg_route in config.routes:
            scrapers = registry.get_scrapers_for_route(cfg_route)
            for scraper in scrapers:
                try:
                    await scraper.setup()
                    try:
                        records = await scraper.scrape(cfg_route)
                        for record in records:
                            store.store(record)
                    finally:
                        await scraper.teardown()
                except Exception:
                    pass  # Log and continue, like the real scheduler

        all_records = store.get_all()
        # GoogleFlights returns 2 records
        assert len(all_records) == 2
        assert all(r.airline == "GF" for r in all_records)


@pytest.mark.integration
class TestCLIValidateConfig:
    """Test the CLI validate-config command with a real config file."""

    def test_validate_config_with_real_config_file(self) -> None:
        """validate-config should succeed with the project's config.yaml."""
        from cheap_travel_finder.cli import cli

        # The CLI expects config.yaml in the current working directory.
        # Ensure we run from the project root where config.yaml lives.
        project_root = Path(__file__).resolve().parent.parent
        original_cwd = os.getcwd()
        try:
            os.chdir(project_root)
            runner = CliRunner()
            result = runner.invoke(cli, ["validate-config"])
        finally:
            os.chdir(original_cwd)

        assert result.exit_code == 0
        assert "Environment OK" in result.output or "✓" in result.output
        assert "Configuration OK" in result.output or "✓" in result.output
        assert "All validations passed" in result.output
