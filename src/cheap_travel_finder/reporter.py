"""Trend reporter for CheapTravelFinder.

Generates price trend summaries and chronological history from stored
PriceRecords. Computes price direction (rising, falling, stable) based
on the last 7 days of data.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from cheap_travel_finder.config import RouteConfig
from cheap_travel_finder.models import PriceRecord, RouteSummary
from cheap_travel_finder.store import PriceStore

logger = logging.getLogger(__name__)


class TrendReporter:
    """Generates price trend summaries from historical data."""

    def __init__(self, store: PriceStore) -> None:
        """Initialize the trend reporter.

        Args:
            store: A PriceStore instance used to query historical price records.
        """
        self._store = store

    def summary(self, route: RouteConfig) -> RouteSummary | None:
        """Generate min/max/current price and trend direction for a route.

        Queries the store for all records matching the route's origin and
        destination, then computes aggregate statistics.

        Args:
            route: The route configuration to summarize.

        Returns:
            A RouteSummary with price statistics and trend direction,
            or None if no records exist for the route.
        """
        records = self._store.query(origin=route.origin, destination=route.destination)
        if not records:
            logger.warning(
                "No records found for route %s -> %s", route.origin, route.destination
            )
            return None

        sorted_records = sorted(records, key=lambda r: r.scraped_at)
        prices = [r.price for r in sorted_records]
        min_price = min(prices)
        max_price = max(prices)
        current_price = sorted_records[-1].price
        currency = sorted_records[-1].currency
        first_seen = sorted_records[0].scraped_at
        last_seen = sorted_records[-1].scraped_at
        direction = self.compute_direction(sorted_records)

        return RouteSummary(
            origin=route.origin,
            destination=route.destination,
            outbound_date=route.outbound_date,
            return_date=route.return_date,
            min_price=min_price,
            max_price=max_price,
            current_price=current_price,
            currency=currency,
            direction=direction,
            record_count=len(sorted_records),
            first_seen=first_seen,
            last_seen=last_seen,
        )

    def history(self, route: RouteConfig) -> list[PriceRecord]:
        """Return chronologically ordered price history for a route.

        Args:
            route: The route configuration to retrieve history for.

        Returns:
            A list of PriceRecords sorted by scraped_at ascending.
        """
        records = self._store.query(origin=route.origin, destination=route.destination)
        return sorted(records, key=lambda r: r.scraped_at)

    def day_over_day_change(
        self, route: RouteConfig
    ) -> tuple[Decimal, Decimal] | None:
        """Compute day-over-day price change for the cheapest flight.

        Groups records by date (using scraped_at date), finds the cheapest
        price per day, and computes the change between the two most recent days.

        Args:
            route: The route configuration to analyze.

        Returns:
            Tuple of (absolute_change, percentage_change) where absolute_change
            is today_cheapest - yesterday_cheapest and percentage_change is
            (today - yesterday) / yesterday * 100. Returns None if fewer than
            2 days of data exist.
        """
        records = self._store.query(origin=route.origin, destination=route.destination)
        if not records:
            return None

        # Group records by date and find cheapest per day
        daily_cheapest: dict[str, Decimal] = {}
        by_date: defaultdict[str, list[Decimal]] = defaultdict(list)
        for record in records:
            day_key = record.scraped_at.strftime("%Y-%m-%d")
            by_date[day_key].append(record.price)

        for day_key, prices in by_date.items():
            daily_cheapest[day_key] = min(prices)

        # Need at least 2 distinct days
        sorted_days = sorted(daily_cheapest.keys())
        if len(sorted_days) < 2:
            return None

        yesterday_price = daily_cheapest[sorted_days[-2]]
        today_price = daily_cheapest[sorted_days[-1]]

        absolute_change = today_price - yesterday_price
        percentage_change = (absolute_change / yesterday_price) * Decimal("100")

        return (absolute_change, percentage_change)

    def compute_direction(self, records: list[PriceRecord]) -> str:
        """Compute price direction from the last 7 days of records.

        Filters records to those within the last 7 days from the most recent
        record's timestamp. Compares the earliest and latest prices in that
        window.

        Args:
            records: A list of PriceRecords (need not be sorted).

        Returns:
            'rising' if latest price > earliest price,
            'falling' if latest price < earliest price,
            'stable' if latest price == earliest price,
            'insufficient_data' if fewer than 2 records in the 7-day window.
        """
        if len(records) < 2:
            return "insufficient_data"

        sorted_records = sorted(records, key=lambda r: r.scraped_at)
        latest_time = sorted_records[-1].scraped_at
        seven_days_ago = latest_time - timedelta(days=7)

        recent = [r for r in sorted_records if r.scraped_at >= seven_days_ago]

        if len(recent) < 2:
            return "insufficient_data"

        earliest_price = recent[0].price
        latest_price = recent[-1].price

        if latest_price > earliest_price:
            return "rising"
        if latest_price < earliest_price:
            return "falling"
        return "stable"
