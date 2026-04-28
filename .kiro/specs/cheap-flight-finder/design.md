# Design Document: CheapTravelFinder

## Overview

CheapTravelFinder is a Python CLI application that automatically scrapes flight prices from airline websites on a daily schedule, stores historical price data, and generates trend reports. The system uses a plugin-based scraper architecture so new airlines can be added without modifying core code.

### Key Design Decisions

1. **Python 3.12+** — Modern typing features, broad ecosystem, portfolio-friendly.
2. **Playwright (async)** — Airline sites are JavaScript-heavy SPAs. Playwright handles dynamic rendering, is faster than Selenium, and has native async support. Headless Chromium keeps resource usage low.
3. **APScheduler** — Lightweight in-process scheduler with cron-style triggers. No external dependencies (no Redis, no Celery). Fits a single-machine daily-run use case perfectly.
4. **Pydantic v2** — Configuration validation, data model serialization, and `.env` loading via `pydantic-settings`. One library covers config + data validation.
5. **CSV + JSON Lines dual storage** — CSV for human inspection in spreadsheets; JSONL for programmatic querying. Both are append-only and git-friendly.
6. **Hypothesis** — Property-based testing library for Python. Mature, well-documented, integrates with pytest.

### Technology Stack

| Layer | Technology | Version (pinned) |
|---|---|---|
| Language | Python | ≥3.12 |
| Browser automation | playwright | 1.49.x |
| Scheduling | APScheduler | 3.10.x |
| Config / validation | pydantic + pydantic-settings | 2.x |
| CLI | click | 8.1.x |
| Logging | stdlib `logging` + `logging.handlers.RotatingFileHandler` | — |
| Testing | pytest + hypothesis | latest stable |
| Linting | ruff | latest stable |
| Type checking | mypy | latest stable |
| Dependency management | pip + requirements.txt (pinned) | — |

## Architecture

### High-Level Architecture

```mermaid
graph TD
    CLI[CLI Entry Point<br/>click] --> Scheduler[Scheduler<br/>APScheduler]
    CLI --> Reporter[Trend Reporter]
    Scheduler --> Registry[Scraper Registry]
    Registry --> AviancaScraper[Avianca Scraper]
    Registry --> CopaScraper[Copa Scraper]
    Registry --> FutureScraper[... Future Scrapers]
    AviancaScraper --> Browser[Playwright Browser Pool]
    CopaScraper --> Browser
    FutureScraper --> Browser
    AviancaScraper --> Store[Price Store]
    CopaScraper --> Store
    Registry --> Store
    Reporter --> Store
    ConfigMgr[Configuration Manager<br/>Pydantic] --> Scheduler
    ConfigMgr --> Registry
    ConfigMgr --> Store
    ConfigMgr --> Reporter
    Logging[Logging<br/>stdlib] -.-> Scheduler
    Logging -.-> Registry
    Logging -.-> Store
```

### Component Interaction Flow (Daily Scrape)

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant R as Scraper Registry
    participant C as Config Manager
    participant Sc as Scraper (Avianca/Copa)
    participant B as Playwright Browser
    participant PS as Price Store
    participant L as Logger

    S->>L: Log run start
    S->>C: Get configured routes
    C-->>S: List[RouteConfig]
    loop For each route
        S->>R: get_scrapers(route)
        R-->>S: List[Scraper]
        loop For each scraper
            S->>Sc: scrape(route)
            Sc->>B: Navigate & extract price
            B-->>Sc: Raw page data
            Sc->>Sc: Parse price
            alt Success
                Sc-->>S: PriceRecord
                S->>PS: store(record)
                S->>L: Log price (INFO)
            else Failure
                Sc-->>S: ScraperError
                S->>L: Log error (ERROR)
            end
        end
    end
    S->>L: Log run end + summary
```

### Directory Structure

```
cheap-travel-finder/
├── .env.example              # Environment variable template
├── .gitignore
├── .kiro/                    # Kiro specs and steering
│   ├── specs/
│   └── steering/
├── README.md
├── requirements.txt          # Pinned dependencies
├── requirements-dev.txt      # Dev/test dependencies
├── config.yaml               # Route configuration
├── data/                     # Price data (gitignored)
│   ├── prices.csv
│   └── prices.jsonl
├── logs/                     # Log files (gitignored)
├── src/
│   └── cheap_travel_finder/
│       ├── __init__.py
│       ├── cli.py            # Click CLI entry point
│       ├── config.py         # Configuration Manager (Pydantic)
│       ├── models.py         # Data models (PriceRecord, RouteConfig, etc.)
│       ├── scheduler.py      # APScheduler wrapper
│       ├── store.py          # Price Store (CSV + JSONL)
│       ├── reporter.py       # Trend Reporter
│       ├── registry.py       # Scraper Registry
│       ├── browser.py        # Playwright browser pool management
│       └── scrapers/
│           ├── __init__.py
│           ├── base.py       # Abstract Scraper interface
│           ├── avianca.py    # Avianca scraper
│           └── copa.py       # Copa Airlines scraper
└── tests/
    ├── __init__.py
    ├── conftest.py           # Shared fixtures
    ├── test_config.py
    ├── test_models.py
    ├── test_store.py
    ├── test_reporter.py
    ├── test_registry.py
    └── test_scrapers/
        ├── test_avianca.py
        └── test_copa.py
```

## Components and Interfaces

### 1. Scraper Interface (`scrapers/base.py`)

```python
from abc import ABC, abstractmethod
from models import RouteConfig, PriceRecord, ScraperError

class BaseScraper(ABC):
    """Abstract base class that all airline scrapers must implement."""

    @property
    @abstractmethod
    def airline_name(self) -> str:
        """Human-readable airline name (e.g., 'Avianca')."""
        ...

    @property
    @abstractmethod
    def airline_code(self) -> str:
        """Short code for the airline (e.g., 'AV')."""
        ...

    @abstractmethod
    async def scrape(self, route: RouteConfig) -> PriceRecord:
        """
        Scrape the cheapest price for the given route.

        Args:
            route: The route configuration to scrape.

        Returns:
            A PriceRecord with the scraped price data.

        Raises:
            ScraperError: If the price cannot be retrieved.
        """
        ...

    async def setup(self) -> None:
        """Optional hook called once before scraping begins."""
        pass

    async def teardown(self) -> None:
        """Optional hook called after all scraping is done."""
        pass
```

### 2. Scraper Registry (`registry.py`)

```python
class ScraperRegistry:
    """Manages registration and lookup of airline scraper modules."""

    def register(self, scraper_class: type[BaseScraper]) -> None:
        """Register a scraper class. Validates it implements BaseScraper."""
        ...

    def get_scrapers_for_route(self, route: RouteConfig) -> list[BaseScraper]:
        """Return scraper instances for the airlines configured on a route."""
        ...

    def get_all_scrapers(self) -> dict[str, type[BaseScraper]]:
        """Return all registered scraper classes keyed by airline_code."""
        ...

    def validate_scraper(self, scraper_class: type[BaseScraper]) -> bool:
        """Check that a class properly implements the BaseScraper interface."""
        ...
```

### 3. Configuration Manager (`config.py`)

```python
from pydantic_settings import BaseSettings
from pydantic import BaseModel, field_validator

class EnvConfig(BaseSettings):
    """Environment variables loaded from .env file."""
    model_config = SettingsConfigDict(env_file=".env")

    proxy_url: str | None = None
    log_level: str = "INFO"
    schedule_hour: int = 8
    schedule_minute: int = 0
    data_dir: str = "data"
    log_dir: str = "logs"

class RouteConfig(BaseModel):
    """A single route to track."""
    origin: str          # IATA code, e.g. "GRU"
    destination: str     # IATA code, e.g. "SJO"
    outbound_date: date
    return_date: date
    airlines: list[str]  # Airline codes, e.g. ["AV", "CM"]

    @field_validator("origin", "destination")
    @classmethod
    def validate_airport_code(cls, v: str) -> str:
        if not v.isalpha() or len(v) != 3:
            raise ValueError(f"Invalid IATA code: {v}")
        return v.upper()

class AppConfig(BaseModel):
    """Top-level configuration loaded from config.yaml."""
    routes: list[RouteConfig]

def load_config(config_path: str = "config.yaml") -> AppConfig:
    """Load and validate the YAML configuration file."""
    ...

def load_env() -> EnvConfig:
    """Load and validate environment variables."""
    ...
```

### 4. Price Store (`store.py`)

```python
class PriceStore:
    """Append-only storage for price records in CSV and JSONL formats."""

    def __init__(self, data_dir: Path):
        ...

    def store(self, record: PriceRecord) -> None:
        """Append a PriceRecord to both CSV and JSONL files."""
        ...

    def query(
        self,
        airline: str | None = None,
        origin: str | None = None,
        destination: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[PriceRecord]:
        """Query stored records with optional filters."""
        ...

    def get_all(self) -> list[PriceRecord]:
        """Return all stored PriceRecords."""
        ...
```

### 5. Trend Reporter (`reporter.py`)

```python
class TrendReporter:
    """Generates price trend summaries from historical data."""

    def __init__(self, store: PriceStore):
        ...

    def summary(self, route: RouteConfig) -> RouteSummary:
        """
        Generate min/max/current price and trend direction for a route.
        Returns RouteSummary with direction: 'rising' | 'falling' | 'stable'.
        """
        ...

    def history(self, route: RouteConfig) -> list[PriceRecord]:
        """Return chronologically ordered price history for a route."""
        ...

    def compute_direction(self, records: list[PriceRecord]) -> str:
        """
        Compute price direction from the last 7 days of records.
        Returns 'rising', 'falling', or 'stable'.
        Requires at least 2 records; returns 'insufficient_data' otherwise.
        """
        ...
```

### 6. Scheduler (`scheduler.py`)

```python
class ScrapingScheduler:
    """Wraps APScheduler to run daily scraping jobs."""

    def __init__(self, config: AppConfig, env: EnvConfig,
                 registry: ScraperRegistry, store: PriceStore):
        ...

    async def run_scraping_cycle(self) -> None:
        """Execute one full scraping cycle across all routes and scrapers."""
        ...

    def start(self) -> None:
        """Start the scheduler with the configured cron trigger."""
        ...

    def stop(self) -> None:
        """Gracefully stop the scheduler."""
        ...
```

### 7. CLI (`cli.py`)

```python
import click

@click.group()
def cli():
    """CheapTravelFinder — Track flight prices automatically."""
    ...

@cli.command()
def run():
    """Start the scheduler for daily price scraping."""
    ...

@cli.command()
def scrape_now():
    """Run a single scraping cycle immediately."""
    ...

@cli.command()
@click.option("--route", help="Route in ORIGIN-DEST format, e.g. GRU-SJO")
def report(route: str | None):
    """Show price trend report for tracked routes."""
    ...

@cli.command()
def validate_config():
    """Validate the configuration file and environment."""
    ...
```

## Data Models

### PriceRecord

```python
from pydantic import BaseModel
from datetime import datetime, date
from decimal import Decimal

class PriceRecord(BaseModel):
    """A single scraped price data point."""
    airline: str            # Airline code, e.g. "AV"
    airline_name: str       # Full name, e.g. "Avianca"
    origin: str             # IATA code
    destination: str        # IATA code
    outbound_date: date
    return_date: date
    price: Decimal          # Price amount
    currency: str           # ISO 4217 code, e.g. "USD"
    scraped_at: datetime    # UTC timestamp of when price was captured

    def to_csv_row(self) -> list[str]:
        """Serialize to a list of strings for CSV writing."""
        ...

    @classmethod
    def csv_headers(cls) -> list[str]:
        """Return CSV column headers."""
        ...

    def to_jsonl(self) -> str:
        """Serialize to a JSON string for JSONL writing."""
        ...

    @classmethod
    def from_jsonl(cls, line: str) -> "PriceRecord":
        """Deserialize from a JSON string."""
        ...
```

### RouteSummary

```python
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
    direction: str          # 'rising' | 'falling' | 'stable' | 'insufficient_data'
    record_count: int
    first_seen: datetime
    last_seen: datetime
```

### ScraperError

```python
class ScraperError(Exception):
    """Raised when a scraper fails to retrieve a price."""
    def __init__(self, airline: str, route: RouteConfig, message: str,
                 original_error: Exception | None = None):
        self.airline = airline
        self.route = route
        self.message = message
        self.original_error = original_error
        super().__init__(f"[{airline}] {route.origin}->{route.destination}: {message}")
```

### CSV Format

```csv
airline,airline_name,origin,destination,outbound_date,return_date,price,currency,scraped_at
AV,Avianca,GRU,SJO,2025-07-24,2025-08-04,450.00,USD,2025-06-15T08:00:00Z
CM,Copa Airlines,GRU,SJO,2025-07-24,2025-08-04,520.00,USD,2025-06-15T08:01:00Z
```

### JSONL Format

```json
{"airline":"AV","airline_name":"Avianca","origin":"GRU","destination":"SJO","outbound_date":"2025-07-24","return_date":"2025-08-04","price":"450.00","currency":"USD","scraped_at":"2025-06-15T08:00:00Z"}
```

### Configuration File (`config.yaml`)

```yaml
routes:
  - origin: GRU
    destination: SJO
    outbound_date: "2025-07-24"
    return_date: "2025-08-04"
    airlines: [AV, CM]
```

### Environment Variables (`.env.example`)

```env
# Proxy (optional, for avoiding rate limits)
PROXY_URL=

# Logging
LOG_LEVEL=INFO

# Schedule (24h format, UTC)
SCHEDULE_HOUR=8
SCHEDULE_MINUTE=0

# Data storage directory
DATA_DIR=data

# Log directory
LOG_DIR=logs
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Price record store round-trip

*For any* valid PriceRecord, storing it in the Price Store and then reading all records back should return a list that contains a record equal to the original on all fields (airline, airline_name, origin, destination, outbound_date, return_date, price, currency, scraped_at).

**Validates: Requirements 1.3, 5.1**

### Property 2: Scraping cycle completeness despite failures

*For any* set of configured routes and registered scrapers, and *for any* subset of (scraper, route) pairs that fail with errors, the scraping cycle should still attempt every (scraper, route) pair exactly once, and all non-failing pairs should produce stored PriceRecords.

**Validates: Requirements 1.2, 1.4**

### Property 3: Configuration YAML round-trip

*For any* valid AppConfig (containing any number of RouteConfig entries with valid IATA codes, dates, and airline lists), serializing to YAML and loading back via the Configuration Manager should produce an AppConfig equal to the original.

**Validates: Requirements 3.1, 3.2**

### Property 4: Route configuration validation

*For any* RouteConfig with a valid 3-letter alphabetic origin, valid 3-letter alphabetic destination, outbound_date before return_date, and non-empty airlines list, validation should succeed. *For any* RouteConfig where any of these constraints is violated, validation should fail with an error message that identifies the specific invalid field.

**Validates: Requirements 3.4, 3.5**

### Property 5: Query filter correctness

*For any* set of stored PriceRecords and *for any* combination of filter criteria (airline, origin, destination, date range), every record returned by the query should match all specified filters, and every record in the store that matches all filters should be present in the result.

**Validates: Requirements 5.2**

### Property 6: Append-only storage invariant

*For any* sequence of PriceRecords stored one at a time, after storing the Nth record, all N-1 previously stored records should still be present and unchanged in the store.

**Validates: Requirements 5.4**

### Property 7: Trend summary min/max/current correctness

*For any* non-empty list of PriceRecords for a route, the Trend Reporter's summary should report a min_price equal to the minimum price in the list, a max_price equal to the maximum price in the list, and a current_price equal to the price of the record with the latest scraped_at timestamp.

**Validates: Requirements 6.1**

### Property 8: Price history chronological ordering

*For any* set of PriceRecords for a route, the Trend Reporter's history output should return the records sorted by scraped_at in ascending order.

**Validates: Requirements 6.2**

### Property 9: Price direction computation

*For any* list of 2 or more PriceRecords within the last 7 days for a route, the Trend Reporter's direction should be 'rising' if the latest price is higher than the earliest, 'falling' if lower, and 'stable' if equal. *For any* list with fewer than 2 records, the direction should be 'insufficient_data'.

**Validates: Requirements 6.3, 6.4**

### Property 10: Registry dynamic scraper inclusion

*For any* scraper class that correctly implements BaseScraper, after registering it with the Scraper Registry, calling get_scrapers_for_route with a route that includes that scraper's airline_code should return an instance of that scraper.

**Validates: Requirements 2.3**

### Property 11: Registry interface validation

*For any* class that does NOT implement the BaseScraper interface (missing required methods or properties), attempting to register it with the Scraper Registry should raise a validation error. *For any* class that correctly implements BaseScraper, registration should succeed.

**Validates: Requirements 9.4**

## Error Handling

### Scraper Errors

| Error Scenario | Handling Strategy |
|---|---|
| Page load timeout | Raise `ScraperError` with timeout details. Scheduler logs and continues to next scraper/route. |
| Element not found (selector changed) | Raise `ScraperError` indicating the expected element was missing. Likely means the airline changed their page layout. |
| Price parsing failure (unexpected format) | Raise `ScraperError` with the raw text that couldn't be parsed. |
| Network error / DNS failure | Raise `ScraperError` wrapping the original network exception. |
| Browser crash | Playwright auto-restarts browser context. If persistent, raise `ScraperError`. |
| Rate limiting / CAPTCHA | Raise `ScraperError` indicating access was blocked. Log at WARNING level for manual investigation. |

### Configuration Errors

| Error Scenario | Handling Strategy |
|---|---|
| Config file not found | Exit with error message showing expected path. |
| Invalid YAML syntax | Exit with YAML parse error and line number. |
| Invalid RouteConfig fields | Log validation error per route, skip invalid routes, continue with valid ones. |
| Missing required env var | Exit with descriptive message naming the missing variable. |
| Invalid env var value (e.g., non-integer for SCHEDULE_HOUR) | Exit with validation error from Pydantic. |

### Storage Errors

| Error Scenario | Handling Strategy |
|---|---|
| Data directory doesn't exist | Auto-create the directory on first write. |
| File permission error | Exit with descriptive error. |
| Corrupted JSONL line during read | Log warning with line number, skip the corrupted line, continue reading. |
| Disk full | Raise IOError, scheduler logs the failure. |

### Scheduler Errors

| Error Scenario | Handling Strategy |
|---|---|
| All scrapers fail in a run | Log summary of all failures at ERROR level. Do not exit — wait for next scheduled run. |
| Scheduler process interrupted (SIGINT/SIGTERM) | Graceful shutdown: finish current scraper, store any pending records, then exit. |
| Unhandled exception in scraping cycle | Catch at top level, log full traceback, continue scheduler for next run. |

## Testing Strategy

### Testing Framework

- **pytest** — Test runner and assertion framework
- **hypothesis** — Property-based testing library for Python
- **pytest-asyncio** — Async test support for Playwright-based tests
- **unittest.mock** / **pytest-mock** — Mocking for scrapers and external dependencies

### Test Categories

#### 1. Property-Based Tests (Hypothesis)

Each correctness property from the design document maps to a single Hypothesis test. All property tests run a minimum of 100 iterations.

| Property | Test File | What It Generates |
|---|---|---|
| P1: Store round-trip | `test_store.py` | Random PriceRecords with varied fields |
| P2: Scraping cycle completeness | `test_scheduler.py` | Random route/scraper sets with random failure injection |
| P3: Config YAML round-trip | `test_config.py` | Random AppConfig with varying route counts |
| P4: Route validation | `test_config.py` | Random valid and invalid RouteConfigs |
| P5: Query filter correctness | `test_store.py` | Random PriceRecords + random filter combinations |
| P6: Append-only invariant | `test_store.py` | Random sequences of PriceRecords |
| P7: Trend summary correctness | `test_reporter.py` | Random PriceRecord lists with varied prices |
| P8: History ordering | `test_reporter.py` | Random PriceRecords with random timestamps |
| P9: Direction computation | `test_reporter.py` | Random price sequences over 7-day windows |
| P10: Registry inclusion | `test_registry.py` | Random mock scraper classes |
| P11: Registry validation | `test_registry.py` | Random classes with/without BaseScraper interface |

Each test is tagged with a comment:
```python
# Feature: cheap-flight-finder, Property 1: Price record store round-trip
```

#### 2. Unit Tests (pytest)

Unit tests cover specific examples, edge cases, and error conditions:

- **Config**: Loading a known config file, missing file error, invalid YAML
- **Models**: PriceRecord CSV serialization with known values, ScraperError formatting
- **Store**: Empty store queries, corrupted JSONL handling
- **Reporter**: Insufficient data edge case (0-1 records), all-same-price stability
- **Registry**: Duplicate registration, unregistration
- **Scrapers**: Mock page HTML → price extraction for Avianca and Copa

#### 3. Integration Tests

- **End-to-end scraping cycle**: Config → Registry → Mock Scrapers → Store → Reporter
- **CLI commands**: `scrape-now`, `report`, `validate-config` with real config files
- **Scheduler integration**: Verify APScheduler fires the job (short interval for testing)

#### 4. Smoke Tests

- `.env.example` exists and documents all variables
- `requirements.txt` has pinned versions
- `.gitignore` excludes expected patterns
- README contains required sections

### Test Execution

```bash
# Run all tests
pytest

# Run only property-based tests
pytest -m property

# Run with verbose output
pytest -v

# Run specific test file
pytest tests/test_store.py
```

### Test Configuration

```ini
# pytest.ini or pyproject.toml [tool.pytest.ini_options]
[pytest]
markers =
    property: Property-based tests (Hypothesis)
    integration: Integration tests
    smoke: Smoke tests
asyncio_mode = auto
```
