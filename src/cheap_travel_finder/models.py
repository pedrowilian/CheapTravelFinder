"""Data models for CheapTravelFinder."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from pydantic import BaseModel, field_serializer, field_validator

if TYPE_CHECKING:
    from cheap_travel_finder.config import RouteConfig


class PriceRecord(BaseModel):
    """A single scraped price data point with optional flight details."""

    airline: str
    airline_name: str
    origin: str
    destination: str
    outbound_date: date
    return_date: date
    price: Decimal
    currency: str
    scraped_at: datetime

    # Optional fields (backward compatible, default to None)
    stops: int | None = None
    duration: str | None = None
    departure_time: str | None = None
    arrival_time: str | None = None

    @field_validator("scraped_at")
    @classmethod
    def ensure_utc(cls, v: datetime) -> datetime:
        """Ensure scraped_at is always stored as UTC."""
        if v.tzinfo is None:
            return v.replace(tzinfo=UTC)
        return v.astimezone(UTC)

    @field_serializer("price")
    def serialize_price(self, value: Decimal) -> str:
        """Serialize Decimal price as a string to preserve precision."""
        return str(value)

    @field_serializer("scraped_at")
    def serialize_scraped_at(self, value: datetime) -> str:
        """Serialize scraped_at as ISO 8601 UTC string."""
        return value.strftime("%Y-%m-%dT%H:%M:%SZ")

    def to_csv_row(self) -> list[str]:
        """Serialize to a list of strings for CSV writing."""
        return [
            self.airline,
            self.airline_name,
            self.origin,
            self.destination,
            self.outbound_date.isoformat(),
            self.return_date.isoformat(),
            str(self.price),
            self.currency,
            self.scraped_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
            str(self.stops) if self.stops is not None else "",
            self.duration or "",
            self.departure_time or "",
            self.arrival_time or "",
        ]

    @classmethod
    def csv_headers(cls) -> list[str]:
        """Return CSV column headers."""
        return [
            "airline",
            "airline_name",
            "origin",
            "destination",
            "outbound_date",
            "return_date",
            "price",
            "currency",
            "scraped_at",
            "stops",
            "duration",
            "departure_time",
            "arrival_time",
        ]

    def to_jsonl(self) -> str:
        """Serialize to a JSON string for JSONL writing."""
        data = self.model_dump()
        data["outbound_date"] = self.outbound_date.isoformat()
        data["return_date"] = self.return_date.isoformat()
        data["price"] = str(self.price)
        data["scraped_at"] = self.scraped_at.strftime("%Y-%m-%dT%H:%M:%SZ")
        # Include optional fields (None values are serialized as null)
        data["stops"] = self.stops
        data["duration"] = self.duration
        data["departure_time"] = self.departure_time
        data["arrival_time"] = self.arrival_time
        return json.dumps(data, ensure_ascii=False)

    @classmethod
    def from_jsonl(cls, line: str) -> PriceRecord:
        """Deserialize from a JSON string.

        Handles backward compatibility: missing optional fields default to None.
        """
        data = json.loads(line)
        data["price"] = Decimal(data["price"])
        # Ensure backward compatibility for old-format records
        data.setdefault("stops", None)
        data.setdefault("duration", None)
        data.setdefault("departure_time", None)
        data.setdefault("arrival_time", None)
        return cls.model_validate(data)


class RouteSummary(BaseModel):
    """Price trend summary for a single route."""

    origin: str
    destination: str
    outbound_date: date
    return_date: date
    min_price: Decimal
    max_price: Decimal
    current_price: Decimal
    currency: str
    direction: str
    record_count: int
    first_seen: datetime
    last_seen: datetime


class ScraperError(Exception):
    """Raised when a scraper fails to retrieve a price."""

    def __init__(
        self,
        airline: str,
        route: RouteConfig,
        message: str,
        original_error: Exception | None = None,
    ) -> None:
        self.airline = airline
        self.route = route
        self.message = message
        self.original_error = original_error
        super().__init__(f"[{airline}] {route.origin}->{route.destination}: {message}")
