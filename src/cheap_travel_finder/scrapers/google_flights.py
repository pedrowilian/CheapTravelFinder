"""Google Flights scraper module using the fast-flights library.

Replaces the legacy Playwright-based Avianca and Copa scrapers with a single
scraper that queries Google Flights via Protobuf encoding. Returns all airlines
in one call — each flight option becomes a separate PriceRecord.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from fast_flights import FlightData, Passengers, get_flights

from cheap_travel_finder.models import PriceRecord, ScraperError
from cheap_travel_finder.scrapers.base import BaseScraper

if TYPE_CHECKING:
    from fast_flights import Result

    from cheap_travel_finder.config import RouteConfig

logger = logging.getLogger(__name__)


def _parse_flight_price(price_str: str) -> Decimal:
    """Extract a Decimal price from a price string.

    Handles formats like "$450", "$1,234", "450 USD", "$450.00".

    Args:
        price_str: The raw price string from fast-flights (e.g. "$450").

    Returns:
        A positive Decimal representing the price.

    Raises:
        ValueError: If the price cannot be parsed or is not positive.
    """
    # Remove currency symbols, letters, and whitespace
    cleaned = re.sub(r"[A-Za-z$€\s]", "", price_str.strip())

    # Handle comma as thousands separator (e.g., "1,234.56")
    if "," in cleaned and "." in cleaned:
        last_comma = cleaned.rfind(",")
        last_dot = cleaned.rfind(".")
        if last_comma > last_dot:
            # European format: "1.234,56"
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            # US format: "1,234.56"
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        # Treat comma as thousands separator
        cleaned = cleaned.replace(",", "")

    try:
        price = Decimal(cleaned)
    except InvalidOperation as e:
        msg = f"Cannot parse price from: {price_str!r} (cleaned: {cleaned!r})"
        raise ValueError(msg) from e

    if price <= 0:
        msg = f"Price must be positive, got: {price} from {price_str!r}"
        raise ValueError(msg)

    return price


def _parse_stops(stops: str | int | None) -> int:
    """Extract an integer stop count from a stops value.

    Handles formats like "Nonstop", "1 stop", "2 stops", or integer values.

    Args:
        stops: The raw stops value from fast-flights (str, int, or None).

    Returns:
        An integer representing the number of stops (0 for nonstop).
    """
    if stops is None:
        return 0
    if isinstance(stops, int):
        return max(stops, 0)
    if not stops:
        return 0
    lower = stops.lower().strip()
    if "nonstop" in lower or "direct" in lower:
        return 0
    match = re.search(r"(\d+)", lower)
    if match:
        return int(match.group(1))
    return 0


class GoogleFlightsScraper(BaseScraper):
    """Scraper for Google Flights via the fast-flights library.

    Returns ALL airlines in a single call. Each flight option becomes
    a separate PriceRecord.
    """

    @property
    def airline_name(self) -> str:
        """Human-readable scraper name."""
        return "Google Flights"

    @property
    def airline_code(self) -> str:
        """Short code for this scraper."""
        return "GF"

    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        """Query Google Flights and return a PriceRecord per flight option.

        Args:
            route: The route configuration to scrape.

        Returns:
            A list of PriceRecords, one per flight option.

        Raises:
            ScraperError: If fast-flights raises an exception or returns no results.
        """
        logger.info(
            "Scraping Google Flights: %s -> %s (%s to %s)",
            route.origin,
            route.destination,
            route.outbound_date,
            route.return_date,
        )

        try:
            flight_data = [
                FlightData(
                    date=route.outbound_date.isoformat(),
                    from_airport=route.origin,
                    to_airport=route.destination,
                ),
                FlightData(
                    date=route.return_date.isoformat(),
                    from_airport=route.destination,
                    to_airport=route.origin,
                ),
            ]
            result: Result = get_flights(
                flight_data=flight_data,
                trip="round-trip",
                seat="economy",
                passengers=Passengers(adults=1),
            )
        except Exception as e:
            raise ScraperError(
                airline=self.airline_code,
                route=route,
                message=f"fast-flights query failed: {e}",
                original_error=e,
            ) from e

        if not result.flights:
            raise ScraperError(
                airline=self.airline_code,
                route=route,
                message="No flight results returned from Google Flights",
            )

        records: list[PriceRecord] = []
        now = datetime.now(UTC)

        for flight in result.flights:
            # Optionally filter by airlines_filter if configured
            if route.airlines_filter and not any(
                af.lower() in flight.name.lower() for af in route.airlines_filter
            ):
                continue

            try:
                price = _parse_flight_price(flight.price)
            except ValueError as e:
                logger.warning(
                    "Skipping flight with unparseable price: %s (%s)",
                    flight.price,
                    e,
                )
                continue

            record = PriceRecord(
                airline=self.airline_code,
                airline_name=flight.name,
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=price,
                currency="USD",
                scraped_at=now,
                stops=_parse_stops(flight.stops),
                duration=flight.duration,
                departure_time=flight.departure,
                arrival_time=flight.arrival,
            )
            records.append(record)

        if not records:
            raise ScraperError(
                airline=self.airline_code,
                route=route,
                message="No valid flight results after filtering/parsing",
            )

        logger.info(
            "Google Flights returned %d flight(s) for %s->%s",
            len(records),
            route.origin,
            route.destination,
        )
        return records
