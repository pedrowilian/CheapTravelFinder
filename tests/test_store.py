"""Unit tests for PriceStore."""

from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from cheap_travel_finder.models import PriceRecord
from cheap_travel_finder.store import PriceStore


def _make_price_record(**overrides: object) -> PriceRecord:
    """Create a PriceRecord with sensible defaults, allowing field overrides."""
    defaults: dict[str, object] = {
        "airline": "GF",
        "airline_name": "LATAM",
        "origin": "GRU",
        "destination": "SJO",
        "outbound_date": date(2025, 7, 24),
        "return_date": date(2025, 8, 4),
        "price": Decimal("450.00"),
        "currency": "USD",
        "scraped_at": datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC),
    }
    defaults.update(overrides)
    return PriceRecord.model_validate(defaults)


class TestPriceStoreInit:
    """Tests for PriceStore initialization."""

    def test_auto_creates_data_directory(self, tmp_path: Path) -> None:
        data_dir = tmp_path / "nested" / "data"
        assert not data_dir.exists()
        PriceStore(data_dir)
        assert data_dir.exists()

    def test_existing_directory_is_fine(self, tmp_path: Path) -> None:
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        store = PriceStore(data_dir)
        assert store._data_dir == data_dir


class TestPriceStoreStore:
    """Tests for PriceStore.store()."""

    def test_csv_headers_written_on_first_write(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        record = _make_price_record()
        store.store(record)

        csv_path = tmp_path / "prices.csv"
        lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2  # header + 1 data row
        assert lines[0].startswith("airline,")

    def test_csv_headers_not_duplicated_on_second_write(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record())
        store.store(_make_price_record(airline="CM", airline_name="Copa Airlines"))

        csv_path = tmp_path / "prices.csv"
        lines = csv_path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 3  # header + 2 data rows
        # Only the first line should be the header
        header_count = sum(1 for line in lines if line.startswith("airline,"))
        assert header_count == 1

    def test_jsonl_file_created_with_record(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        record = _make_price_record()
        store.store(record)

        jsonl_path = tmp_path / "prices.jsonl"
        assert jsonl_path.exists()
        lines = jsonl_path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1

    def test_store_round_trip(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        original = _make_price_record()
        store.store(original)

        records = store.get_all()
        assert len(records) == 1
        restored = records[0]
        assert restored.airline == original.airline
        assert restored.airline_name == original.airline_name
        assert restored.origin == original.origin
        assert restored.destination == original.destination
        assert restored.outbound_date == original.outbound_date
        assert restored.return_date == original.return_date
        assert restored.price == original.price
        assert restored.currency == original.currency
        assert restored.scraped_at == original.scraped_at

    def test_store_round_trip_with_v2_fields(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        original = _make_price_record(
            stops=1, duration="12 hr 30 min",
            departure_time="6:30 AM", arrival_time="7:00 PM",
        )
        store.store(original)

        records = store.get_all()
        assert len(records) == 1
        restored = records[0]
        assert restored.stops == 1
        assert restored.duration == "12 hr 30 min"
        assert restored.departure_time == "6:30 AM"
        assert restored.arrival_time == "7:00 PM"


class TestPriceStoreQuery:
    """Tests for PriceStore.query()."""

    def test_empty_store_returns_empty_list(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        assert store.query() == []

    def test_filter_by_airline(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(airline="GF"))
        store.store(_make_price_record(airline="CM", airline_name="Copa Airlines"))

        results = store.query(airline="GF")
        assert len(results) == 1
        assert results[0].airline == "GF"

    def test_filter_by_origin(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(origin="GRU"))
        store.store(_make_price_record(origin="BOG"))

        results = store.query(origin="GRU")
        assert len(results) == 1
        assert results[0].origin == "GRU"

    def test_filter_by_destination(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(destination="SJO"))
        store.store(_make_price_record(destination="MDE"))

        results = store.query(destination="SJO")
        assert len(results) == 1
        assert results[0].destination == "SJO"

    def test_filter_by_date_range(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(
            _make_price_record(scraped_at=datetime(2025, 6, 10, 8, 0, 0, tzinfo=UTC))
        )
        store.store(
            _make_price_record(scraped_at=datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC))
        )
        store.store(
            _make_price_record(scraped_at=datetime(2025, 6, 20, 8, 0, 0, tzinfo=UTC))
        )

        results = store.query(
            start_date=datetime(2025, 6, 12, 0, 0, 0, tzinfo=UTC),
            end_date=datetime(2025, 6, 18, 0, 0, 0, tzinfo=UTC),
        )
        assert len(results) == 1
        assert results[0].scraped_at == datetime(2025, 6, 15, 8, 0, 0, tzinfo=UTC)

    def test_filter_with_multiple_criteria(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(airline="GF", origin="GRU"))
        store.store(_make_price_record(airline="CM", origin="GRU", airline_name="Copa Airlines"))
        store.store(_make_price_record(airline="GF", origin="BOG"))

        results = store.query(airline="GF", origin="GRU")
        assert len(results) == 1
        assert results[0].airline == "GF"
        assert results[0].origin == "GRU"

    def test_no_filters_returns_all(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(airline="GF"))
        store.store(_make_price_record(airline="CM", airline_name="Copa Airlines"))

        results = store.query()
        assert len(results) == 2


class TestPriceStoreGetAll:
    """Tests for PriceStore.get_all()."""

    def test_empty_store_returns_empty_list(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        assert store.get_all() == []

    def test_returns_all_stored_records(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record(airline="GF"))
        store.store(_make_price_record(airline="CM", airline_name="Copa Airlines"))

        records = store.get_all()
        assert len(records) == 2


class TestPriceStoreCorruptedData:
    """Tests for corrupted JSONL line handling."""

    def test_corrupted_jsonl_line_is_skipped(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record())

        # Manually append a corrupted line
        jsonl_path = tmp_path / "prices.jsonl"
        with jsonl_path.open("a", encoding="utf-8") as f:
            f.write("this is not valid json\n")

        # Store another valid record
        store.store(_make_price_record(airline="CM", airline_name="Copa Airlines"))

        records = store.get_all()
        assert len(records) == 2  # corrupted line skipped, 2 valid records remain

    def test_empty_lines_are_skipped(self, tmp_path: Path) -> None:
        store = PriceStore(tmp_path)
        store.store(_make_price_record())

        # Manually append empty lines
        jsonl_path = tmp_path / "prices.jsonl"
        with jsonl_path.open("a", encoding="utf-8") as f:
            f.write("\n\n\n")

        records = store.get_all()
        assert len(records) == 1
