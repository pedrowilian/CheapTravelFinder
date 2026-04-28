"""Unit tests for the TrendReporter module."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from cheap_travel_finder.config import RouteConfig
from cheap_travel_finder.models import PriceRecord
from cheap_travel_finder.reporter import TrendReporter
from cheap_travel_finder.store import PriceStore


def _make_route() -> RouteConfig:
    """Create a sample RouteConfig for testing."""
    return RouteConfig(
        origin="GRU",
        destination="SJO",
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        airlines=["GF"],
    )


def _make_record(
    price: Decimal,
    scraped_at: datetime,
    origin: str = "GRU",
    destination: str = "SJO",
) -> PriceRecord:
    """Create a PriceRecord with the given price and timestamp."""
    return PriceRecord(
        airline="GF",
        airline_name="LATAM",
        origin=origin,
        destination=destination,
        outbound_date=date(2025, 7, 24),
        return_date=date(2025, 8, 4),
        price=price,
        currency="USD",
        scraped_at=scraped_at,
    )


def _populated_store(tmp_path: Path, records: list[PriceRecord]) -> PriceStore:
    """Create a PriceStore pre-loaded with the given records."""
    store = PriceStore(tmp_path / "data")
    for record in records:
        store.store(record)
    return store


class TestComputeDirection:
    """Tests for TrendReporter.compute_direction."""

    def test_insufficient_data_zero_records(self, tmp_path: Path) -> None:
        """compute_direction returns 'insufficient_data' for 0 records."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        assert reporter.compute_direction([]) == "insufficient_data"

    def test_insufficient_data_one_record(self, tmp_path: Path) -> None:
        """compute_direction returns 'insufficient_data' for 1 record."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        record = _make_record(Decimal("100.00"), datetime(2025, 6, 15, 8, 0, tzinfo=UTC))
        assert reporter.compute_direction([record]) == "insufficient_data"

    def test_stable_all_same_price(self, tmp_path: Path) -> None:
        """compute_direction returns 'stable' when all prices are equal."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("300.00"), now - timedelta(days=2)),
            _make_record(Decimal("300.00"), now - timedelta(days=1)),
            _make_record(Decimal("300.00"), now),
        ]
        assert reporter.compute_direction(records) == "stable"

    def test_rising_direction(self, tmp_path: Path) -> None:
        """compute_direction returns 'rising' when latest > earliest."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("200.00"), now - timedelta(days=3)),
            _make_record(Decimal("250.00"), now - timedelta(days=1)),
            _make_record(Decimal("300.00"), now),
        ]
        assert reporter.compute_direction(records) == "rising"

    def test_falling_direction(self, tmp_path: Path) -> None:
        """compute_direction returns 'falling' when latest < earliest."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("500.00"), now - timedelta(days=3)),
            _make_record(Decimal("400.00"), now - timedelta(days=1)),
            _make_record(Decimal("350.00"), now),
        ]
        assert reporter.compute_direction(records) == "falling"

    def test_insufficient_data_when_only_one_in_7_day_window(self, tmp_path: Path) -> None:
        """compute_direction returns 'insufficient_data' when only 1 record is within 7 days."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("200.00"), now - timedelta(days=30)),
            _make_record(Decimal("300.00"), now),
        ]
        assert reporter.compute_direction(records) == "insufficient_data"


class TestSummary:
    """Tests for TrendReporter.summary."""

    def test_summary_returns_none_for_empty_store(self, tmp_path: Path) -> None:
        """summary returns None when no records exist for the route."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        route = _make_route()
        assert reporter.summary(route) is None

    def test_summary_with_known_values(self, tmp_path: Path) -> None:
        """summary computes correct min, max, current, direction, and counts."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("450.00"), now - timedelta(days=2)),
            _make_record(Decimal("400.00"), now - timedelta(days=1)),
            _make_record(Decimal("500.00"), now),
        ]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        result = reporter.summary(route)

        assert result is not None
        assert result.origin == "GRU"
        assert result.destination == "SJO"
        assert result.min_price == Decimal("400.00")
        assert result.max_price == Decimal("500.00")
        assert result.current_price == Decimal("500.00")
        assert result.currency == "USD"
        assert result.direction == "rising"
        assert result.record_count == 3
        assert result.first_seen == now - timedelta(days=2)
        assert result.last_seen == now

    def test_summary_single_record(self, tmp_path: Path) -> None:
        """summary with a single record returns insufficient_data direction."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [_make_record(Decimal("450.00"), now)]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        result = reporter.summary(route)

        assert result is not None
        assert result.min_price == Decimal("450.00")
        assert result.max_price == Decimal("450.00")
        assert result.current_price == Decimal("450.00")
        assert result.direction == "insufficient_data"
        assert result.record_count == 1


class TestHistory:
    """Tests for TrendReporter.history."""

    def test_history_returns_empty_for_no_records(self, tmp_path: Path) -> None:
        """history returns an empty list when no records exist."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        route = _make_route()
        assert reporter.history(route) == []

    def test_history_returns_records_in_chronological_order(self, tmp_path: Path) -> None:
        """history returns records sorted by scraped_at ascending."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        # Store records out of order
        records = [
            _make_record(Decimal("500.00"), now),
            _make_record(Decimal("400.00"), now - timedelta(days=2)),
            _make_record(Decimal("450.00"), now - timedelta(days=1)),
        ]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        history = reporter.history(route)

        assert len(history) == 3
        assert history[0].scraped_at <= history[1].scraped_at <= history[2].scraped_at
        assert history[0].price == Decimal("400.00")
        assert history[1].price == Decimal("450.00")
        assert history[2].price == Decimal("500.00")


class TestDayOverDayChange:
    """Tests for TrendReporter.day_over_day_change."""

    def test_returns_none_for_empty_store(self, tmp_path: Path) -> None:
        """day_over_day_change returns None when no records exist."""
        store = PriceStore(tmp_path / "data")
        reporter = TrendReporter(store)
        route = _make_route()
        assert reporter.day_over_day_change(route) is None

    def test_returns_none_for_single_day(self, tmp_path: Path) -> None:
        """day_over_day_change returns None with only 1 day of data."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [_make_record(Decimal("450.00"), now)]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()
        assert reporter.day_over_day_change(route) is None

    def test_price_decrease(self, tmp_path: Path) -> None:
        """day_over_day_change computes correct decrease."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("500.00"), now - timedelta(days=1)),
            _make_record(Decimal("450.00"), now),
        ]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        result = reporter.day_over_day_change(route)
        assert result is not None
        abs_change, pct_change = result
        assert abs_change == Decimal("-50.00")
        assert pct_change == Decimal("-10.0000000000000000000000000000")

    def test_price_increase(self, tmp_path: Path) -> None:
        """day_over_day_change computes correct increase."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("400.00"), now - timedelta(days=1)),
            _make_record(Decimal("480.00"), now),
        ]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        result = reporter.day_over_day_change(route)
        assert result is not None
        abs_change, pct_change = result
        assert abs_change == Decimal("80.00")
        assert pct_change == Decimal("20.0000000000000000000000000000")

    def test_same_price_both_days(self, tmp_path: Path) -> None:
        """day_over_day_change returns zero change when prices are equal."""
        now = datetime(2025, 6, 15, 8, 0, tzinfo=UTC)
        records = [
            _make_record(Decimal("450.00"), now - timedelta(days=1)),
            _make_record(Decimal("450.00"), now),
        ]
        store = _populated_store(tmp_path, records)
        reporter = TrendReporter(store)
        route = _make_route()

        result = reporter.day_over_day_change(route)
        assert result is not None
        abs_change, pct_change = result
        assert abs_change == Decimal("0.00")
        assert pct_change == Decimal("0")
