"""Append-only price store for CheapTravelFinder.

Persists PriceRecords in both CSV (human-readable) and JSONL (programmatic querying)
formats. All writes are append-only to preserve historical data integrity.
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime
from pathlib import Path

from cheap_travel_finder.models import PriceRecord

logger = logging.getLogger(__name__)


class PriceStore:
    """Append-only storage for price records in CSV and JSONL formats."""

    def __init__(self, data_dir: Path) -> None:
        """Initialize the price store, creating the data directory if needed.

        Args:
            data_dir: Path to the directory where price data files are stored.
        """
        self._data_dir = data_dir
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._csv_path = self._data_dir / "prices.csv"
        self._jsonl_path = self._data_dir / "prices.jsonl"
        logger.info("PriceStore initialized with data_dir=%s", self._data_dir)

    def store(self, record: PriceRecord) -> None:
        """Append a PriceRecord to both CSV and JSONL files.

        CSV headers are written automatically on the first write when the file
        does not yet exist or is empty.

        Args:
            record: The PriceRecord to persist.
        """
        self._append_csv(record)
        self._append_jsonl(record)
        logger.info(
            "Stored price record: airline=%s, origin=%s, destination=%s, price=%s %s",
            record.airline,
            record.origin,
            record.destination,
            record.price,
            record.currency,
        )

    def query(
        self,
        airline: str | None = None,
        origin: str | None = None,
        destination: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[PriceRecord]:
        """Query stored records with optional filters.

        Reads from the JSONL file and filters by all specified criteria.
        Corrupted lines are logged and skipped.

        Args:
            airline: Filter by airline code (exact match).
            origin: Filter by origin IATA code (exact match).
            destination: Filter by destination IATA code (exact match).
            start_date: Filter records scraped at or after this datetime.
            end_date: Filter records scraped at or before this datetime.

        Returns:
            A list of PriceRecords matching all specified filters.
        """
        records = self._read_jsonl()
        filtered: list[PriceRecord] = []
        for record in records:
            if airline is not None and record.airline != airline:
                continue
            if origin is not None and record.origin != origin:
                continue
            if destination is not None and record.destination != destination:
                continue
            if start_date is not None and record.scraped_at < start_date:
                continue
            if end_date is not None and record.scraped_at > end_date:
                continue
            filtered.append(record)
        return filtered

    def get_all(self) -> list[PriceRecord]:
        """Return all stored PriceRecords from JSONL.

        Returns:
            A list of all PriceRecords. Corrupted lines are skipped.
        """
        return self._read_jsonl()

    def _append_csv(self, record: PriceRecord) -> None:
        """Append a record to the CSV file, writing headers if needed."""
        write_header = not self._csv_path.exists() or self._csv_path.stat().st_size == 0
        with self._csv_path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow(PriceRecord.csv_headers())
            writer.writerow(record.to_csv_row())

    def _append_jsonl(self, record: PriceRecord) -> None:
        """Append a record to the JSONL file."""
        with self._jsonl_path.open("a", encoding="utf-8") as f:
            f.write(record.to_jsonl() + "\n")

    def _read_jsonl(self) -> list[PriceRecord]:
        """Read all records from the JSONL file, skipping corrupted lines.

        Returns:
            A list of successfully parsed PriceRecords.
        """
        if not self._jsonl_path.exists():
            return []

        records: list[PriceRecord] = []
        with self._jsonl_path.open("r", encoding="utf-8") as f:
            for line_number, line in enumerate(f, start=1):
                stripped = line.strip()
                if not stripped:
                    continue
                try:
                    record = PriceRecord.from_jsonl(stripped)
                    records.append(record)
                except Exception:
                    logger.warning(
                        "Skipping corrupted JSONL line %d in %s: %s",
                        line_number,
                        self._jsonl_path,
                        stripped[:200],
                    )
        return records
