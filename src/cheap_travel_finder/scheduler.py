"""Scraping scheduler for CheapTravelFinder.

Wraps APScheduler to execute daily scraping cycles across all configured
routes and registered scrapers.  Each cycle iterates every route, invokes
every matching scraper, stores successful results, and logs failures.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

if TYPE_CHECKING:
    from decimal import Decimal

    from cheap_travel_finder.config import AppConfig, EnvConfig, RouteConfig
    from cheap_travel_finder.email_notifier import EmailNotifier
    from cheap_travel_finder.models import PriceRecord, RouteSummary
    from cheap_travel_finder.registry import ScraperRegistry
    from cheap_travel_finder.store import PriceStore

logger = logging.getLogger(__name__)


class ScrapingScheduler:
    """Orchestrates daily scraping runs via APScheduler.

    Wires together the application configuration, scraper registry, and
    price store so that a single call to :meth:`start` keeps the process
    running and triggers :meth:`run_scraping_cycle` on a cron schedule.
    """

    def __init__(
        self,
        config: AppConfig,
        env: EnvConfig,
        registry: ScraperRegistry,
        store: PriceStore,
        email_notifier: EmailNotifier | None = None,
    ) -> None:
        self._config = config
        self._env = env
        self._registry = registry
        self._store = store
        self._email_notifier = email_notifier
        self._scheduler: BlockingScheduler | None = None

        logger.info(
            "ScrapingScheduler initialized: routes=%d, schedule=%02d:%02d UTC",
            len(config.routes),
            env.schedule_hour,
            env.schedule_minute,
        )

    # ------------------------------------------------------------------
    # Core scraping cycle
    # ------------------------------------------------------------------

    async def run_scraping_cycle(self, send_email: bool = False) -> None:
        """Execute one full scraping cycle across all routes and scrapers.

        For each configured route the scheduler:
        1. Retrieves matching scrapers from the registry.
        2. Calls ``setup()`` → ``scrape(route)`` → ``teardown()`` on each.
        3. Stores successful :class:`PriceRecord` results (iterates list).
        4. Logs failures at ERROR level and continues.
        5. If **all** scrapers across **all** routes fail, logs a summary.
        6. Optionally sends an email report after completion.
        """
        run_start = datetime.now(tz=UTC)
        logger.info("Scraping cycle started at %s", run_start.isoformat())

        total_attempts = 0
        total_successes = 0
        total_failures = 0
        failure_details: list[str] = []

        for route in self._config.routes:
            route_label = f"{route.origin}->{route.destination}"
            scrapers = self._registry.get_scrapers_for_route(route)

            if not scrapers:
                logger.warning(
                    "No scrapers available for route %s, skipping",
                    route_label,
                )
                continue

            for scraper in scrapers:
                total_attempts += 1
                airline = scraper.airline_code
                try:
                    await scraper.setup()
                    try:
                        records = await scraper.scrape(route)
                        for record in records:
                            self._store.store(record)
                        total_successes += 1
                        logger.info(
                            "Scrape succeeded: airline=%s, route=%s, records=%d",
                            airline,
                            route_label,
                            len(records),
                        )
                    finally:
                        await scraper.teardown()
                except Exception as exc:
                    total_failures += 1
                    detail = f"[{airline}] {route_label}: {exc}"
                    failure_details.append(detail)
                    logger.error(
                        "Scrape failed: airline=%s, route=%s, error=%s",
                        airline,
                        route_label,
                        exc,
                    )

        run_end = datetime.now(tz=UTC)

        # If every single attempt failed, log a summary of all failures.
        if total_attempts > 0 and total_successes == 0:
            logger.error(
                "All %d scraper(s) failed during this run. Failure summary:\n%s",
                total_failures,
                "\n".join(failure_details),
            )

        logger.info(
            "Scraping cycle finished at %s — attempts=%d, successes=%d, failures=%d",
            run_end.isoformat(),
            total_attempts,
            total_successes,
            total_failures,
        )

        # Optionally send email report
        if send_email and self._email_notifier:
            self._send_email_report()

    # ------------------------------------------------------------------
    # Email report
    # ------------------------------------------------------------------

    def _send_email_report(self) -> None:
        """Gather route summaries and send the email report."""
        if self._email_notifier is None or not self._email_notifier.is_configured:
            logger.warning("Email notifier not configured, skipping email report")
            return

        from cheap_travel_finder.reporter import TrendReporter

        reporter = TrendReporter(self._store)
        route_summaries: list[tuple[RouteConfig, RouteSummary]] = []
        top_flights: dict[str, list[PriceRecord]] = {}
        day_over_day: dict[str, tuple[Decimal, Decimal] | None] = {}

        for route in self._config.routes:
            summary = reporter.summary(route)
            if summary is not None:
                route_summaries.append((route, summary))
                route_label = f"{route.origin}->{route.destination}"
                records = self._store.query(
                    origin=route.origin, destination=route.destination
                )
                sorted_records = sorted(records, key=lambda r: r.price)
                top_flights[route_label] = sorted_records[:5]
                day_over_day[route_label] = reporter.day_over_day_change(route)

        self._email_notifier.send_report(
            route_summaries, top_flights, day_over_day
        )

    # ------------------------------------------------------------------
    # Scheduler lifecycle
    # ------------------------------------------------------------------

    def _run_cycle_sync(self) -> None:
        """Bridge called by APScheduler (sync) to run the async cycle."""
        asyncio.run(self.run_scraping_cycle())

    def start(self) -> None:
        """Configure and start APScheduler with a cron trigger.

        The scheduler blocks the calling thread until :meth:`stop` is
        invoked or the process receives a termination signal.
        """
        self._scheduler = BlockingScheduler()
        trigger = CronTrigger(
            hour=self._env.schedule_hour,
            minute=self._env.schedule_minute,
        )
        self._scheduler.add_job(self._run_cycle_sync, trigger=trigger, id="scraping_cycle")
        logger.info(
            "Scheduler starting — cron trigger at %02d:%02d UTC",
            self._env.schedule_hour,
            self._env.schedule_minute,
        )
        self._scheduler.start()

    def stop(self) -> None:
        """Gracefully shut down the scheduler."""
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=True)
            logger.info("Scheduler stopped gracefully")
