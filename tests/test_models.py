"""Unit tests for data models."""

import json
from datetime import date, datetime, timezone
from decimal import Decimal

from cheap_travel_finder.models import PriceRecord, RouteSummary, ScraperError


def _make_price_record(**overrides: object) -> PriceRecord:
    """Create a PriceRecord with sensible defaults, allowing field overrides."""
    defaults: dict[str, object] = {
        "airline": "AV",
        "airline_name": "Avianca",
        "origin": "GRU",
        "destination": "SJO",
        "outbound_date": date(2025, 7, 24),
        "return_date": date(2025, 8, 4),
        "price": Decimal("450.00"),
        "currency": "USD",
        "scraped_at": datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc),
    }
    defaults.update(overrides)
    return PriceRecord.model_validate(defaults)


class TestPriceRecord:
    """Tests for PriceRecord model."""

    def test_creation_with_valid_fields(self) -> None:
        record = _make_price_record()
        assert record.airline == "AV"
        assert record.airline_name == "Avianca"
        assert record.origin == "GRU"
        assert record.destination == "SJO"
        assert record.outbound_date == date(2025, 7, 24)
        assert record.return_date == date(2025, 8, 4)
        assert record.price == Decimal("450.00")
        assert record.currency == "USD"
        assert record.scraped_at == datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc)

    def test_scraped_at_naive_datetime_gets_utc(self) -> None:
        record = _make_price_record(scraped_at=datetime(2025, 6, 15, 8, 0, 0))
        assert record.scraped_at.tzinfo == timezone.utc

    def test_to_csv_row_with_known_values(self) -> None:
        record = _make_price_record()
        row = record.to_csv_row()
        assert row == [
            "AV",
            "Avianca",
            "GRU",
            "SJO",
            "2025-07-24",
            "2025-08-04",
            "450.00",
            "USD",
            "2025-06-15T08:00:00Z",
        ]

    def test_csv_headers(self) -> None:
        headers = PriceRecord.csv_headers()
        assert headers == [
            "airline",
            "airline_name",
            "origin",
            "destination",
            "outbound_date",
            "return_date",
            "price",
            "currency",
            "scraped_at",
        ]

    def test_csv_row_length_matches_headers(self) -> None:
        record = _make_price_record()
        assert len(record.to_csv_row()) == len(PriceRecord.csv_headers())

    def test_to_jsonl_produces_valid_json(self) -> None:
        record = _make_price_record()
        line = record.to_jsonl()
        data = json.loads(line)
        assert data["airline"] == "AV"
        assert data["price"] == "450.00"
        assert data["scraped_at"] == "2025-06-15T08:00:00Z"
        assert data["outbound_date"] == "2025-07-24"

    def test_from_jsonl_round_trip(self) -> None:
        original = _make_price_record()
        line = original.to_jsonl()
        restored = PriceRecord.from_jsonl(line)
        assert restored.airline == original.airline
        assert restored.airline_name == original.airline_name
        assert restored.origin == original.origin
        assert restored.destination == original.destination
        assert restored.outbound_date == original.outbound_date
        assert restored.return_date == original.return_date
        assert restored.price == original.price
        assert restored.currency == original.currency
        assert restored.scraped_at == original.scraped_at

    def test_jsonl_round_trip_preserves_decimal_precision(self) -> None:
        record = _make_price_record(price=Decimal("1234.56"))
        restored = PriceRecord.from_jsonl(record.to_jsonl())
        assert restored.price == Decimal("1234.56")

    def test_model_dump_serializes_price_as_string(self) -> None:
        record = _make_price_record()
        dumped = record.model_dump()
        assert dumped["price"] == "450.00"


class TestRouteSummary:
    """Tests for RouteSummary model."""

    def test_creation_with_valid_fields(self) -> None:
        summary = RouteSummary(
            origin="GRU",
            destination="SJO",
            outbound_date=date(2025, 7, 24),
            return_date=date(2025, 8, 4),
            min_price=Decimal("400.00"),
            max_price=Decimal("600.00"),
            current_price=Decimal("450.00"),
            currency="USD",
            direction="falling",
            record_count=10,
            first_seen=datetime(2025, 6, 1, 8, 0, 0, tzinfo=timezone.utc),
            last_seen=datetime(2025, 6, 15, 8, 0, 0, tzinfo=timezone.utc),
        )
        assert summary.min_price == Decimal("400.00")
        assert summary.max_price == Decimal("600.00")
        assert summary.current_price == Decimal("450.00")
        assert summary.direction == "falling"
        assert summary.record_count == 10


class TestScraperError:
    """Tests for ScraperError exception."""

    def test_error_message_formatting(self) -> None:
        # ScraperError expects a RouteConfig, so we create a minimal mock
        class _FakeRoute:
            origin = "GRU"
            destination = "SJO"

        error = ScraperError(
            airline="AV",
            route=_FakeRoute(),  # type: ignore[arg-type]
            message="Page load timeout",
            original_error=TimeoutError("connection timed out"),
        )
        assert str(error) == "[AV] GRU->SJO: Page load timeout"
        assert error.airline == "AV"
        assert error.message == "Page load timeout"
        assert isinstance(error.original_error, TimeoutError)

    def test_error_without_original_error(self) -> None:
        class _FakeRoute:
            origin = "BOG"
            destination = "MDE"

        error = ScraperError(
            airline="CM",
            route=_FakeRoute(),  # type: ignore[arg-type]
            message="Element not found",
        )
        assert error.original_error is None
        assert "[CM] BOG->MDE: Element not found" in str(error)

    def test_error_is_exception_subclass(self) -> None:
        assert issubclass(ScraperError, Exception)
