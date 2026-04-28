# Design Document: V2 Flights Email Automation

## Overview

V2 replaces the Playwright-based airline scrapers (Avianca, Copa) with a single `GoogleFlightsScraper` powered by the `fast-flights` library. This eliminates browser dependencies, removes the need for API keys, and returns all airlines in one call via Google Flights' Protobuf-encoded API. The upgrade also adds automated HTML email reports via Gmail SMTP, Windows Task Scheduler integration for zero-maintenance daily runs, and rich terminal output using the `rich` library.

### Key Design Decisions

1. **fast-flights library** — Queries Google Flights via Protobuf encoding. No browser, no API key, no paid service. Returns multiple flight options (all airlines) per route in a single call. Uses the stable v2 API with `FlightData`, `Passengers`, and `get_flights`.
2. **Single scraper replaces two** — `GoogleFlightsScraper` replaces both `AviancaScraper` and `CopaScraper`. One call returns all airlines, so per-airline scrapers are unnecessary. The scraper still implements `BaseScraper` for registry compatibility.
3. **Gmail SMTP with smtplib** — Python's built-in `smtplib` + `email.mime` for email delivery. No external email service. Requires only a free Gmail account with an App Password.
4. **HTML email with inline CSS** — Email clients strip `<style>` tags, so all styling is inline. Color-coded price trends, arrow symbols, and tabular layout.
5. **Windows Task Scheduler** — Batch script + PowerShell setup script. Runs in background without an open terminal. Logs to timestamped files.
6. **Rich terminal output** — `rich` library for colored tables, progress bars, and formatted error messages. Replaces plain `click.echo` output.
7. **Enhanced PriceRecord** — New optional fields (stops, duration, departure_time, arrival_time) with `None` defaults for backward compatibility.
8. **Hypothesis** — Property-based testing library for Python, carried forward from v1.

### Technology Stack

| Layer | Technology | Version (pinned) |
|---|---|---|
| Language | Python | ≥3.12 |
| Flight data | fast-flights | latest stable |
| Email | smtplib + email.mime (stdlib) | — |
| Terminal UI | rich | latest stable |
| Scheduling (in-process) | APScheduler | 3.10.x |
| Config / validation | pydantic + pydantic-settings | 2.x |
| CLI | click | 8.1.x |
| YAML parsing | PyYAML | 6.0.x |
| Logging | stdlib `logging` + `RotatingFileHandler` | — |
| Testing | pytest + hypothesis | latest stable |
| Linting | ruff | latest stable |
| Type checking | mypy | latest stable |

### What's Removed

| Component | Reason |
|---|---|
| playwright | Replaced by fast-flights (no browser needed) |
| AviancaScraper | Replaced by GoogleFlightsScraper |
| CopaScraper | Replaced by GoogleFlightsScraper |
| browser.py (BrowserPool) | No longer needed without Playwright |

## Architecture

### High-Level Architecture

```mermaid
graph TD
    CLI[CLI Entry Point<br/>click + rich] --> Scheduler[Scheduler<br/>APScheduler]
    CLI --> Reporter[Trend Reporter]
    CLI --> EmailCmd[Email Report Command]
    CLI --> SetupCmd[Setup Scheduler Command]
    Scheduler --> Registry[Scraper Registry]
    Registry --> GFScraper[GoogleFlights Scraper<br/>fast-flights]
    GFScraper --> Store[Price Store<br/>CSV + JSONL]
    Reporter --> Store
    EmailNotifier[Email Notifier<br/>smtplib + SMTP] --> Reporter
    EmailNotifier --> Store
    Scheduler --> EmailNotifier
    ConfigMgr[Configuration Manager<br/>Pydantic] --> Scheduler
    ConfigMgr --> Registry
    ConfigMgr --> Store
    ConfigMgr --> Reporter
    ConfigMgr --> EmailNotifier
    Logging[Logging<br/>stdlib] -.-> Scheduler
    Logging -.-> Registry
    Logging -.-> Store
    Logging -.-> EmailNotifier
    TaskScheduler[Windows Task Scheduler<br/>run_daily.bat + setup_scheduler.ps1] --> CLI
    GHActions[GitHub Actions<br/>daily-scrape.yml] --> CLI
```

### Component Interaction Flow (Daily Scrape + Email)

```mermaid
sequenceDiagram
    participant TS as Task Scheduler / GH Actions
    participant CLI as CLI
    participant S as Scheduler
    participant R as Scraper Registry
    participant GF as GoogleFlightsScraper
    participant FF as fast-flights
    participant PS as Price Store
    participant TR as Trend Reporter
    participant EN as Email Notifier
    participant L as Logger

    TS->>CLI: python -m cheap_travel_finder scrape-now --email
    CLI->>S: run_scraping_cycle()
    S->>L: Log run start
    loop For each route
        S->>R: get_scrapers_for_route(route)
        R-->>S: [GoogleFlightsScraper]
        S->>GF: scrape(route)
        GF->>FF: get_flights(flight_data=[...], trip="round-trip", ...)
        FF-->>GF: Result (flights list)
        loop For each flight in result.flights
            GF->>GF: Build PriceRecord
            GF-->>S: list[PriceRecord]
        end
        S->>PS: store(records)
        S->>L: Log prices (INFO)
    end
    S->>L: Log run end + summary
    CLI->>EN: send_report()
    EN->>TR: summary(route) for each route
    TR->>PS: query records
    TR-->>EN: RouteSummary per route
    EN->>EN: Build HTML email
    EN->>EN: Send via Gmail SMTP
    EN->>L: Log email sent
```

### Directory Structure (V2 Changes)

```
cheap-travel-finder/
├── .env.example              # Updated with email env vars
├── .github/
│   └── workflows/
│       ├── ci.yml            # Existing CI workflow
│       └── daily-scrape.yml  # NEW: Optional daily scrape + email
├── config.yaml               # Updated: airlines_filter optional
├── run_daily.bat             # NEW: Windows batch script
├── setup_scheduler.ps1       # NEW: PowerShell scheduler setup
├── requirements.txt          # Updated: +fast-flights, +rich, -playwright
├── requirements-dev.txt      # Unchanged
├── src/
│   └── cheap_travel_finder/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py            # Updated: new commands, rich output
│       ├── config.py         # Updated: email env vars, airlines_filter
│       ├── models.py         # Updated: enhanced PriceRecord
│       ├── scheduler.py      # Updated: multi-record storage, email trigger
│       ├── store.py          # Unchanged (append-only, backward compatible)
│       ├── reporter.py       # Updated: day-over-day change computation
│       ├── registry.py       # Unchanged
│       ├── logging_config.py # Unchanged
│       ├── email_notifier.py # NEW: Gmail SMTP email module
│       ├── browser.py        # REMOVED (or kept as dead code for reference)
│       └── scrapers/
│           ├── __init__.py   # Updated: register GoogleFlightsScraper
│           ├── base.py       # Updated: scrape returns list[PriceRecord]
│           ├── google_flights.py  # NEW: fast-flights scraper
│           ├── avianca.py    # DEPRECATED (kept for reference)
│           └── copa.py       # DEPRECATED (kept for reference)
└── tests/
    ├── conftest.py           # Updated fixtures
    ├── test_models.py        # Updated for new PriceRecord fields
    ├── test_store.py         # Updated for backward compat tests
    ├── test_reporter.py      # Updated for day-over-day
    ├── test_email_notifier.py # NEW
    └── test_scrapers/
        ├── __init__.py
        └── test_google_flights.py  # NEW
```

## Components and Interfaces

### 1. GoogleFlightsScraper (`scrapers/google_flights.py`)

The new scraper replaces Avianca and Copa scrapers. It uses `fast-flights` to query Google Flights and returns multiple `PriceRecord` objects (one per flight option).

```python
from fast_flights import FlightData, Passengers, get_flights, Result

class GoogleFlightsScraper(BaseScraper):
    """Scraper for Google Flights via the fast-flights library.

    Returns ALL airlines in a single call. Each flight option becomes
    a separate PriceRecord.
    """

    @property
    def airline_name(self) -> str:
        return "Google Flights"

    @property
    def airline_code(self) -> str:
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

        records = []
        now = datetime.now(UTC)
        for flight in result.flights:
            # Optionally filter by airlines_filter if configured
            record = PriceRecord(
                airline=self.airline_code,
                airline_name=flight.name,  # e.g., "LATAM", "Avianca"
                origin=route.origin,
                destination=route.destination,
                outbound_date=route.outbound_date,
                return_date=route.return_date,
                price=_parse_flight_price(flight.price),
                currency="USD",
                scraped_at=now,
                stops=_parse_stops(flight.stops),
                duration=flight.duration,
                departure_time=flight.departure,
                arrival_time=flight.arrival,
            )
            records.append(record)

        return records
```

**Design rationale**: The `BaseScraper.scrape()` return type changes from `PriceRecord` to `list[PriceRecord]` since Google Flights returns multiple options per query. This is a breaking change to the interface but necessary since the old per-airline model doesn't apply. The scheduler is updated to handle lists.

### 2. Updated BaseScraper Interface (`scrapers/base.py`)

```python
class BaseScraper(ABC):
    @property
    @abstractmethod
    def airline_name(self) -> str: ...

    @property
    @abstractmethod
    def airline_code(self) -> str: ...

    @abstractmethod
    async def scrape(self, route: RouteConfig) -> list[PriceRecord]:
        """Scrape prices for the given route.

        Returns:
            A list of PriceRecords (one or more).

        Raises:
            ScraperError: If prices cannot be retrieved.
        """
        ...

    async def setup(self) -> None: ...
    async def teardown(self) -> None: ...
```

### 3. Email Notifier (`email_notifier.py`)

```python
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

class EmailNotifier:
    """Sends HTML email reports via Gmail SMTP."""

    SMTP_HOST = "smtp.gmail.com"
    SMTP_PORT = 587

    def __init__(self, env: EnvConfig) -> None:
        self._sender = env.gmail_address
        self._password = env.gmail_app_password
        self._recipients = env.email_recipients

    @property
    def is_configured(self) -> bool:
        """Return True if email credentials are present."""
        return bool(self._sender and self._password and self._recipients)

    def send_report(
        self,
        route_summaries: list[tuple[RouteConfig, RouteSummary]],
        top_flights: dict[str, list[PriceRecord]],
    ) -> None:
        """Compose and send the HTML email report.

        Args:
            route_summaries: List of (route, summary) tuples.
            top_flights: Dict mapping route label to top 5 cheapest flights.

        Raises:
            Logs error and returns without crashing on SMTP failure.
        """
        if not self.is_configured:
            logger.warning("Email not configured, skipping send")
            return

        html = self._build_html(route_summaries, top_flights)
        cheapest = self._find_cheapest_price(route_summaries)
        subject = f"✈️ Flight Deals — Cheapest: {cheapest}"

        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = self._sender
        msg["To"] = ", ".join(self._recipients)
        msg.attach(MIMEText(html, "html"))

        try:
            with smtplib.SMTP(self.SMTP_HOST, self.SMTP_PORT) as server:
                server.starttls()
                server.login(self._sender, self._password)
                server.sendmail(self._sender, self._recipients, msg.as_string())
            logger.info("Email report sent to %s", self._recipients)
        except Exception as e:
            logger.error("Failed to send email: %s", e)

    def _build_html(self, ...) -> str:
        """Build the HTML email body with inline CSS."""
        ...

    def _find_cheapest_price(self, ...) -> str:
        """Extract cheapest price string for the subject line."""
        ...
```

### 4. Updated Configuration Manager (`config.py`)

```python
class EnvConfig(BaseSettings):
    """Environment variables loaded from .env file."""
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Existing fields
    proxy_url: str | None = None
    log_level: str = "INFO"
    schedule_hour: int = 8
    schedule_minute: int = 0
    data_dir: str = "data"
    log_dir: str = "logs"

    # NEW: Email configuration (all optional)
    gmail_address: str | None = None
    gmail_app_password: str | None = None
    email_recipients: list[str] = []

    @field_validator("email_recipients", mode="before")
    @classmethod
    def parse_recipients(cls, v: str | list[str] | None) -> list[str]:
        """Parse comma-separated email recipients string."""
        if v is None or v == "":
            return []
        if isinstance(v, str):
            return [addr.strip() for addr in v.split(",") if addr.strip()]
        return v


class RouteConfig(BaseModel):
    """A single route to track."""
    origin: str
    destination: str
    outbound_date: date
    return_date: date
    airlines: list[str]
    airlines_filter: list[str] | None = None  # NEW: optional filter
```

### 5. Updated Scheduler (`scheduler.py`)

The scheduler is updated to handle `list[PriceRecord]` from scrapers and optionally trigger email after a cycle.

```python
class ScrapingScheduler:
    def __init__(
        self,
        config: AppConfig,
        env: EnvConfig,
        registry: ScraperRegistry,
        store: PriceStore,
        email_notifier: EmailNotifier | None = None,
    ) -> None:
        ...

    async def run_scraping_cycle(self, send_email: bool = False) -> None:
        """Execute one full scraping cycle.

        For each route, calls each scraper and stores all returned records.
        Optionally sends an email report after completion.
        """
        for route in self._config.routes:
            scrapers = self._registry.get_scrapers_for_route(route)
            for scraper in scrapers:
                records = await scraper.scrape(route)  # now returns list
                for record in records:
                    self._store.store(record)

        if send_email and self._email_notifier:
            self._send_email_report()
```

### 6. Updated CLI (`cli.py`)

New commands and rich output integration:

```python
@cli.command()
def email_report() -> None:
    """Run a scraping cycle and send the email report immediately."""
    ...

@cli.command()
@click.option("--time", default="08:00", help="Daily execution time (HH:MM)")
def setup_scheduler(time: str) -> None:
    """Register a Windows Task Scheduler task for daily execution."""
    ...

@cli.command()
def scrape_now() -> None:
    """Run a single scraping cycle with rich terminal output."""
    # Uses GoogleFlightsScraper via registry
    # Displays rich progress bar and summary table
    ...
```

### 7. Updated Trend Reporter (`reporter.py`)

New method for day-over-day price change:

```python
class TrendReporter:
    def day_over_day_change(
        self, route: RouteConfig
    ) -> tuple[Decimal, Decimal] | None:
        """Compute day-over-day price change for the cheapest flight.

        Returns:
            Tuple of (absolute_change, percentage_change) or None if
            fewer than 2 days of data exist.
        """
        ...
```

### 8. Windows Task Scheduler Scripts

**`run_daily.bat`**:
```batch
@echo off
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -m cheap_travel_finder email-report >> logs\daily_%date:~-4,4%%date:~-7,2%%date:~-10,2%.log 2>&1
```

**`setup_scheduler.ps1`**:
```powershell
param(
    [string]$Time = "08:00",
    [string]$TaskName = "CheapTravelFinder-DailyScrape"
)

$action = New-ScheduledTaskAction `
    -Execute (Join-Path $PSScriptRoot "run_daily.bat") `
    -WorkingDirectory $PSScriptRoot

$trigger = New-ScheduledTaskTrigger -Daily -At $Time

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Description "Daily flight price scraping and email report"
```

### 9. GitHub Actions Daily Workflow (`.github/workflows/daily-scrape.yml`)

```yaml
name: Daily Flight Scrape

on:
  schedule:
    - cron: '0 12 * * *'  # Daily at 12:00 UTC
  workflow_dispatch:

jobs:
  scrape:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - run: pip install -r requirements.txt
      - name: Run scrape
        env:
          GMAIL_ADDRESS: ${{ secrets.GMAIL_ADDRESS }}
          GMAIL_APP_PASSWORD: ${{ secrets.GMAIL_APP_PASSWORD }}
          EMAIL_RECIPIENTS: ${{ secrets.EMAIL_RECIPIENTS }}
        run: python -m cheap_travel_finder email-report
      - name: Commit price data
        run: |
          git config user.name "github-actions[bot]"
          git config user.email "github-actions[bot]@users.noreply.github.com"
          git add data/
          git diff --cached --quiet || git commit -m "chore(data): update daily price data"
          git push
```

## Data Models

### Enhanced PriceRecord

```python
class PriceRecord(BaseModel):
    """A single scraped price data point with optional flight details."""

    # Existing fields (unchanged)
    airline: str            # Scraper code, e.g. "GF"
    airline_name: str       # Actual airline name, e.g. "LATAM"
    origin: str             # IATA code
    destination: str        # IATA code
    outbound_date: date
    return_date: date
    price: Decimal          # Price amount
    currency: str           # ISO 4217 code
    scraped_at: datetime    # UTC timestamp

    # NEW optional fields (backward compatible)
    stops: int | None = None            # Number of stops (0 = direct)
    duration: str | None = None         # e.g. "12 hr 30 min"
    departure_time: str | None = None   # e.g. "6:30 AM"
    arrival_time: str | None = None     # e.g. "7:00 PM"
```

**Backward compatibility**: New fields default to `None`. Existing JSONL records without these fields deserialize correctly via Pydantic's default handling. CSV headers are extended with new columns appended at the end; existing CSV readers that don't expect the new columns continue to work.

### Updated CSV Format

```csv
airline,airline_name,origin,destination,outbound_date,return_date,price,currency,scraped_at,stops,duration,departure_time,arrival_time
GF,LATAM,GRU,SJO,2025-07-24,2025-08-04,450.00,USD,2025-06-15T08:00:00Z,1,12 hr 30 min,6:30 AM,7:00 PM
GF,Avianca,GRU,SJO,2025-07-24,2025-08-04,520.00,USD,2025-06-15T08:00:00Z,0,8 hr 15 min,10:00 AM,6:15 PM
```

### Updated JSONL Format

```json
{"airline":"GF","airline_name":"LATAM","origin":"GRU","destination":"SJO","outbound_date":"2025-07-24","return_date":"2025-08-04","price":"450.00","currency":"USD","scraped_at":"2025-06-15T08:00:00Z","stops":1,"duration":"12 hr 30 min","departure_time":"6:30 AM","arrival_time":"7:00 PM"}
```

### Updated Environment Variables (`.env.example`)

```env
# Existing variables (unchanged)
PROXY_URL=
LOG_LEVEL=INFO
SCHEDULE_HOUR=8
SCHEDULE_MINUTE=0
DATA_DIR=data
LOG_DIR=logs

# NEW: Email Configuration (optional — skip to disable email reports)
# Gmail address used as the sender
GMAIL_ADDRESS=
# Gmail App Password (NOT your regular password)
# Generate at: https://myaccount.google.com/apppasswords
GMAIL_APP_PASSWORD=
# Comma-separated list of recipient email addresses
EMAIL_RECIPIENTS=user1@gmail.com,user2@gmail.com
```

### Updated Configuration File (`config.yaml`)

```yaml
routes:
  - origin: GRU
    destination: SJO
    outbound_date: "2025-07-24"
    return_date: "2025-08-04"
    airlines: [GF]
    # airlines_filter: [LATAM, Avianca]  # Optional: filter results by airline name
```

### Updated Dependencies (`requirements.txt`)

```
fast-flights>=2.0
rich>=13.0
apscheduler==3.10.4
pydantic==2.10.6
pydantic-settings==2.7.1
click==8.1.8
pyyaml==6.0.2
```

**Removed**: `playwright==1.49.1`

### HTML Email Template Structure

The email body uses inline CSS for maximum email client compatibility:

```
┌─────────────────────────────────────────────┐
│  ✈️ CheapTravelFinder — Daily Price Report  │
│  Scraped at: 2025-06-15 08:00 UTC           │
├─────────────────────────────────────────────┤
│  Route: GRU → SJO                           │
│  Dates: 2025-07-24 → 2025-08-04             │
│                                              │
│  ┌─ Price Summary ─────────────────────┐    │
│  │ Cheapest: $450.00 (LATAM, 1 stop)  │    │
│  │ Change:   ↓ -$30.00 (-6.25%) 🟢    │    │
│  │ Min ever: $420.00 | Max: $600.00   │    │
│  │ Trend:    falling ↓                 │    │
│  └─────────────────────────────────────┘    │
│                                              │
│  Top 5 Cheapest Flights:                     │
│  ┌──────────┬────────┬──────┬──────────┐    │
│  │ Airline  │ Price  │Stops │ Duration │    │
│  ├──────────┼────────┼──────┼──────────┤    │
│  │ LATAM    │ $450   │  1   │ 12h 30m  │    │
│  │ Avianca  │ $480   │  0   │ 8h 15m   │    │
│  │ Copa     │ $520   │  1   │ 10h 45m  │    │
│  │ ...      │ ...    │ ...  │ ...      │    │
│  └──────────┴────────┴──────┴──────────┘    │
└─────────────────────────────────────────────┘
```



## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: PriceRecord JSONL round-trip

*For any* valid PriceRecord (with or without the optional fields stops, duration, departure_time, arrival_time), serializing it to JSONL via `to_jsonl()` and deserializing back via `from_jsonl()` should produce a PriceRecord equal to the original on all fields.

**Validates: Requirements 2.5, 2.3**

### Property 2: Backward-compatible deserialization defaults

*For any* valid PriceRecord serialized to JSONL, if the optional fields (stops, duration, departure_time, arrival_time) are removed from the JSON string before deserialization, the resulting PriceRecord should have those fields set to `None` and all other fields equal to the original.

**Validates: Requirements 2.4, 2.2**

### Property 3: Flight result to PriceRecord mapping completeness

*For any* mock `Result` object containing N flights (N ≥ 1), each with a name, price, stops, duration, departure, and arrival, the `GoogleFlightsScraper.scrape()` method should return exactly N PriceRecords, and each PriceRecord's airline_name, price, stops, duration, departure_time, and arrival_time should match the corresponding flight's fields.

**Validates: Requirements 1.2, 1.7**

### Property 4: HTML report content completeness

*For any* list of route summaries (each with origin, destination, dates, cheapest price, airline, stops, duration, trend direction, and day-over-day change), the generated HTML email should contain: a table section for each route, the cheapest price and airline name for each route, the scrape timestamp, and the route origin/destination. The email subject line should contain the overall cheapest price.

**Validates: Requirements 3.1, 4.1, 4.6**

### Property 5: Top 5 cheapest flights selection

*For any* list of PriceRecords for a route (with at least 5 records), the "Top 5 Cheapest Flights" section of the HTML email should contain exactly the 5 records with the lowest prices, sorted by price ascending.

**Validates: Requirements 4.2**

### Property 6: Day-over-day price change computation

*For any* two positive Decimal prices (yesterday's cheapest and today's cheapest), the day-over-day change should equal `today - yesterday` for the absolute change and `(today - yesterday) / yesterday * 100` for the percentage change. *For any* route with fewer than 2 days of data, the result should be `None`.

**Validates: Requirements 4.3, 10.3, 10.4**

### Property 7: Comma-separated email recipients parsing

*For any* list of valid email address strings, joining them with commas (with optional whitespace) and parsing via `EnvConfig.parse_recipients` should produce a list equal to the original (after stripping whitespace).

**Validates: Requirements 8.5**

### Property 8: Same scraped_at timestamp for all records in a scrape

*For any* mock `Result` object containing N flights (N ≥ 2), all PriceRecords returned by `GoogleFlightsScraper.scrape()` should have identical `scraped_at` timestamps.

**Validates: Requirements 10.2**

## Error Handling

### Scraper Errors (GoogleFlightsScraper)

| Error Scenario | Handling Strategy |
|---|---|
| fast-flights raises exception (network, parsing, Protobuf) | Catch all exceptions, wrap in `ScraperError` with route details and original exception. Scheduler logs and continues. |
| fast-flights returns empty results (no flights) | Raise `ScraperError` with descriptive message. Scheduler logs and continues to next route. |
| Price parsing failure (unexpected format from flight.price) | Raise `ScraperError` with the raw price string. Log at ERROR level. |
| Google Flights rate limiting or blocking | fast-flights may raise an exception. Wrapped in `ScraperError`. Log at WARNING for investigation. |

### Email Errors

| Error Scenario | Handling Strategy |
|---|---|
| SMTP connection refused | Log error with host:port details. Return without crashing. Scraping data is still saved. |
| SMTP authentication failure (wrong App Password) | Log error with "authentication failed" message. Return without crashing. |
| SMTP timeout | Log error with timeout details. Return without crashing. |
| No email credentials configured | Log warning "Email not configured, skipping send". No SMTP connection attempted. |
| Invalid recipient address (bounce) | SMTP server handles bounces asynchronously. Not detectable at send time. |
| HTML template rendering error | Catch exception, log error, skip email for this cycle. |

### Configuration Errors

| Error Scenario | Handling Strategy |
|---|---|
| Config file not found | Exit with error message showing expected path (unchanged from v1). |
| Invalid YAML syntax | Exit with YAML parse error and line number (unchanged from v1). |
| Invalid RouteConfig fields | Log validation error per route, skip invalid routes (unchanged from v1). |
| Missing email env vars | Email fields default to None/empty. EmailNotifier.is_configured returns False. No crash. |
| Invalid EMAIL_RECIPIENTS format | Pydantic validator strips empty entries. Malformed addresses pass through (SMTP server rejects). |

### Storage Errors

| Error Scenario | Handling Strategy |
|---|---|
| Data directory doesn't exist | Auto-create on first write (unchanged from v1). |
| Corrupted JSONL line during read | Log warning, skip line, continue (unchanged from v1). |
| Old-format JSONL without new fields | Pydantic defaults new fields to None. No error. |

### Task Scheduler Errors

| Error Scenario | Handling Strategy |
|---|---|
| PowerShell script lacks admin privileges | Script outputs descriptive error. CLI displays the error. |
| Batch script can't find venv | Script exits with error code. Logged to timestamped log file. |
| Python not on PATH | Batch script fails. Error captured in log file. |

## Testing Strategy

### Testing Framework

- **pytest** — Test runner and assertion framework
- **hypothesis** — Property-based testing library for Python
- **pytest-mock** — Mocking for external dependencies (fast-flights, smtplib)
- **pytest-asyncio** — Async test support (configured with `asyncio_mode = auto`)

### Test Categories

#### 1. Property-Based Tests (Hypothesis)

Each correctness property maps to a single Hypothesis test. All property tests run a minimum of 100 iterations.

| Property | Test File | What It Generates |
|---|---|---|
| P1: PriceRecord JSONL round-trip | `test_models.py` | Random PriceRecords with/without optional fields |
| P2: Backward-compatible deserialization | `test_models.py` | Random PriceRecords, strip optional fields from JSONL |
| P3: Flight-to-record mapping | `test_scrapers/test_google_flights.py` | Random mock Result objects with N flights |
| P4: HTML report content completeness | `test_email_notifier.py` | Random route summaries and flight records |
| P5: Top 5 cheapest selection | `test_email_notifier.py` | Random PriceRecord lists (≥5 records) |
| P6: Day-over-day price change | `test_reporter.py` | Random positive Decimal price pairs |
| P7: Email recipients parsing | `test_config.py` | Random lists of email address strings |
| P8: Same scraped_at timestamp | `test_scrapers/test_google_flights.py` | Random mock Result objects with ≥2 flights |

Each test is tagged with:
```python
# Feature: v2-flights-email-automation, Property 1: PriceRecord JSONL round-trip
@pytest.mark.property
@settings(max_examples=100)
```

#### 2. Unit Tests (pytest)

Unit tests cover specific examples, edge cases, and error conditions:

- **Models**: PriceRecord with new optional fields, CSV serialization with new columns, backward compat deserialization with known old-format data
- **GoogleFlightsScraper**: Mock fast-flights returning empty results → ScraperError, mock fast-flights raising exception → ScraperError, round-trip FlightData construction, airlines_filter filtering
- **EmailNotifier**: SMTP connection failure handling, authentication failure handling, no credentials → skip, correct SMTP host/port/STARTTLS, arrow symbol mapping (↑/↓/→), color code mapping (green/red/gray)
- **Config**: EnvConfig with email vars, EnvConfig without email vars (defaults), RouteConfig with airlines_filter, RouteConfig without airlines_filter
- **Reporter**: Day-over-day with insufficient data → None, day-over-day with known values
- **CLI**: email-report command wiring, setup-scheduler command wiring, scrape-now uses GoogleFlightsScraper

#### 3. Integration Tests

- **End-to-end scraping cycle**: Config → Registry → Mock GoogleFlightsScraper → Store → Reporter → EmailNotifier (mocked SMTP)
- **CLI commands**: `email-report`, `scrape-now`, `setup-scheduler` with real config files and mocked externals

#### 4. Smoke Tests

- `run_daily.bat` exists and contains venv activation + python command
- `setup_scheduler.ps1` exists and contains Register-ScheduledTask
- `.env.example` documents all new environment variables (GMAIL_ADDRESS, GMAIL_APP_PASSWORD, EMAIL_RECIPIENTS)
- `requirements.txt` includes fast-flights and rich, does not include playwright
- `.github/workflows/daily-scrape.yml` exists with cron trigger and git commit step
- GoogleFlightsScraper is a subclass of BaseScraper and can be registered

### Test Execution

```bash
# Run all tests
pytest

# Run only property-based tests
pytest -m property

# Run only smoke tests
pytest -m smoke

# Run only integration tests
pytest -m integration

# Run specific test file
pytest tests/test_email_notifier.py

# Run with verbose output
pytest -v
```

### Hypothesis Strategies

Custom strategies for generating valid domain objects:

```python
# PriceRecord strategy (with optional fields)
@st.composite
def price_records(draw):
    return PriceRecord(
        airline=draw(st.sampled_from(["GF"])),
        airline_name=draw(st.text(alphabet=st.characters(whitelist_categories=("L",)), min_size=1, max_size=20)),
        origin=draw(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=3, max_size=3)),
        destination=draw(st.text(alphabet="ABCDEFGHIJKLMNOPQRSTUVWXYZ", min_size=3, max_size=3)),
        outbound_date=draw(st.dates(min_value=date(2025, 1, 1), max_value=date(2026, 12, 31))),
        return_date=draw(st.dates(min_value=date(2025, 1, 2), max_value=date(2026, 12, 31))),
        price=draw(st.decimals(min_value=Decimal("0.01"), max_value=Decimal("99999.99"), places=2)),
        currency=draw(st.sampled_from(["USD", "BRL", "CRC"])),
        scraped_at=draw(st.datetimes(timezones=st.just(UTC))),
        stops=draw(st.one_of(st.none(), st.integers(min_value=0, max_value=5))),
        duration=draw(st.one_of(st.none(), st.text(min_size=1, max_size=20))),
        departure_time=draw(st.one_of(st.none(), st.text(min_size=1, max_size=10))),
        arrival_time=draw(st.one_of(st.none(), st.text(min_size=1, max_size=10))),
    )
```
