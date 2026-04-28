# Implementation Plan: V2 Flights Email Automation

## Overview

Upgrade CheapTravelFinder from v0.1.0 to v0.2.0 by replacing Playwright-based airline scrapers with a single `GoogleFlightsScraper` powered by the `fast-flights` library, adding automated HTML email reports via Gmail SMTP, Windows Task Scheduler integration, optional GitHub Actions daily workflow, and rich terminal output. This is an upgrade to an existing codebase — tasks modify existing files where appropriate and create new modules where needed.

## Tasks

- [ ] 1. Update dependencies and project configuration
  - [ ] 1.1 Update `requirements.txt` with V2 dependencies
    - Remove `playwright==1.49.1`
    - Add `fast-flights>=2.0` and `rich>=13.0`
    - Keep existing: `apscheduler==3.10.4`, `pydantic==2.10.6`, `pydantic-settings==2.7.1`, `click==8.1.8`, `pyyaml==6.0.2`
    - _Requirements: 11.1, 11.6_

  - [ ] 1.2 Update `.env.example` with email environment variables
    - Add `GMAIL_ADDRESS=` with description comment (sender email)
    - Add `GMAIL_APP_PASSWORD=` with description comment and link to App Password generation page
    - Add `EMAIL_RECIPIENTS=user1@gmail.com,user2@gmail.com` with description comment
    - Keep all existing variables unchanged
    - _Requirements: 8.1, 8.2, 8.4_

  - [ ] 1.3 Update `config.yaml` to use GoogleFlights scraper
    - Change `airlines: [AV, CM]` to `airlines: [GF]`
    - Add commented-out `airlines_filter` example
    - _Requirements: 8.3_

  - [ ] 1.4 Update `pyproject.toml` version to `0.2.0`
    - Change `version = "0.1.0"` to `version = "0.2.0"`
    - _Requirements: (version bump)_

- [ ] 2. Enhance data models for V2
  - [ ] 2.1 Update `PriceRecord` in `src/cheap_travel_finder/models.py`
    - Add optional fields: `stops: int | None = None`, `duration: str | None = None`, `departure_time: str | None = None`, `arrival_time: str | None = None`
    - Update `to_csv_row()` to include new fields at the end
    - Update `csv_headers()` to include new column names
    - Update `to_jsonl()` to serialize new fields
    - Update `from_jsonl()` to handle missing new fields with `None` defaults (backward compatibility)
    - _Requirements: 2.1, 2.2, 2.3, 2.4_

  - [ ]* 2.2 Write property test for PriceRecord JSONL round-trip (Property 1)
    - **Property 1: PriceRecord JSONL round-trip**
    - Generate random PriceRecords with and without optional fields (stops, duration, departure_time, arrival_time). Serialize via `to_jsonl()` and deserialize via `from_jsonl()`. Assert all fields are equal.
    - **Validates: Requirements 2.5, 2.3**

  - [ ]* 2.3 Write property test for backward-compatible deserialization (Property 2)
    - **Property 2: Backward-compatible deserialization defaults**
    - Generate random PriceRecords, serialize to JSONL, strip optional fields from the JSON string, deserialize back. Assert optional fields are `None` and all other fields match.
    - **Validates: Requirements 2.4, 2.2**

  - [ ]* 2.4 Write unit tests for enhanced PriceRecord
    - Test CSV serialization with new fields using known values
    - Test JSONL round-trip with all optional fields populated
    - Test JSONL deserialization from old-format data (missing new fields)
    - Test CSV headers include new columns at the end
    - _Requirements: 2.1, 2.2, 2.3, 2.4_


- [ ] 3. Checkpoint - Verify models and dependencies
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 4. Update configuration manager for V2
  - [ ] 4.1 Update `EnvConfig` in `src/cheap_travel_finder/config.py`
    - Add `gmail_address: str | None = None` field
    - Add `gmail_app_password: str | None = None` field
    - Add `email_recipients: list[str] = []` field
    - Add `parse_recipients` field validator that splits comma-separated strings into a list, stripping whitespace and filtering empty entries
    - _Requirements: 8.1, 8.2, 8.5_

  - [ ] 4.2 Update `RouteConfig` in `src/cheap_travel_finder/config.py`
    - Add `airlines_filter: list[str] | None = None` optional field
    - Ensure existing validation (IATA codes, date ordering) still works
    - _Requirements: 8.3_

  - [ ]* 4.3 Write property test for email recipients parsing (Property 7)
    - **Property 7: Comma-separated email recipients parsing**
    - Generate random lists of valid email address strings, join with commas (with optional whitespace), parse via `EnvConfig.parse_recipients`. Assert the result equals the original list after stripping.
    - **Validates: Requirements 8.5**

  - [ ]* 4.4 Write unit tests for V2 configuration
    - Test EnvConfig loads email variables from environment
    - Test EnvConfig defaults email fields to None/empty when not set
    - Test RouteConfig with airlines_filter set
    - Test RouteConfig without airlines_filter (defaults to None)
    - Test parse_recipients with comma-separated string, empty string, and None
    - _Requirements: 8.1, 8.2, 8.3_

- [ ] 5. Implement GoogleFlights scraper
  - [ ] 5.1 Update `BaseScraper` in `src/cheap_travel_finder/scrapers/base.py`
    - Change `scrape()` return type from `PriceRecord` to `list[PriceRecord]`
    - Update docstring to reflect the new return type
    - _Requirements: 1.3_

  - [ ] 5.2 Create `src/cheap_travel_finder/scrapers/google_flights.py`
    - Implement `GoogleFlightsScraper(BaseScraper)` with `airline_name = "Google Flights"` and `airline_code = "GF"`
    - Implement `scrape(route)` that creates two `FlightData` objects (outbound + return), calls `get_flights()` with `trip="round-trip"`, `seat="economy"`, `passengers=Passengers(adults=1)`
    - Parse each flight result into a `PriceRecord` with all fields (airline_name from flight.name, price parsed from flight.price, stops, duration, departure_time, arrival_time)
    - Implement `_parse_flight_price(price_str)` helper to extract Decimal from price strings like "$450" or "450 USD"
    - Implement `_parse_stops(stops_str)` helper to extract integer from stops strings like "1 stop" or "Nonstop"
    - Apply `airlines_filter` from route config if set, filtering results by airline name
    - Assign same `scraped_at` timestamp (UTC now) to all records in a single scrape call
    - Raise `ScraperError` if fast-flights raises an exception or returns no results
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 1.6, 1.7_

  - [ ] 5.3 Update `src/cheap_travel_finder/scrapers/__init__.py`
    - Replace `AviancaScraper` and `CopaScraper` imports with `GoogleFlightsScraper`
    - Update `get_default_registry()` to register only `GoogleFlightsScraper`
    - Update `__all__` exports
    - _Requirements: 1.3_

  - [ ]* 5.4 Write property test for flight-to-record mapping (Property 3)
    - **Property 3: Flight result to PriceRecord mapping completeness**
    - Generate mock `Result` objects with N flights (N ≥ 1), each with name, price, stops, duration, departure, arrival. Mock `get_flights` to return the Result. Call `scrape()` and assert exactly N PriceRecords returned with matching fields.
    - **Validates: Requirements 1.2, 1.7**

  - [ ]* 5.5 Write property test for same scraped_at timestamp (Property 8)
    - **Property 8: Same scraped_at timestamp for all records in a scrape**
    - Generate mock `Result` objects with N ≥ 2 flights. Call `scrape()` and assert all returned PriceRecords have identical `scraped_at` timestamps.
    - **Validates: Requirements 10.2**

  - [ ]* 5.6 Write unit tests for GoogleFlightsScraper
    - Test scrape with mocked fast-flights returning multiple flights
    - Test scrape raises ScraperError when fast-flights raises exception
    - Test scrape raises ScraperError when fast-flights returns empty results
    - Test `_parse_flight_price` with various price formats ("$450", "450 USD", "$1,234")
    - Test `_parse_stops` with "Nonstop", "1 stop", "2 stops"
    - Test airlines_filter correctly filters results by airline name
    - _Requirements: 1.1, 1.2, 1.5, 1.7_

- [ ] 6. Update scheduler for V2
  - [ ] 6.1 Update `ScrapingScheduler` in `src/cheap_travel_finder/scheduler.py`
    - Add optional `email_notifier: EmailNotifier | None = None` parameter to `__init__`
    - Update `run_scraping_cycle()` to handle `list[PriceRecord]` from scrapers (iterate and store each record)
    - Add `send_email: bool = False` parameter to `run_scraping_cycle()`
    - After scraping completes, if `send_email=True` and email_notifier is configured, call `_send_email_report()`
    - Implement `_send_email_report()` that gathers route summaries and top flights, then calls `email_notifier.send_report()`
    - _Requirements: 1.7, 3.1, 10.2_

  - [ ]* 6.2 Write unit tests for updated scheduler
    - Test run_scraping_cycle stores multiple records from a single scraper call
    - Test run_scraping_cycle with send_email=True triggers email notifier
    - Test run_scraping_cycle with send_email=True but no email_notifier configured skips email
    - _Requirements: 1.7, 3.1_

- [ ] 7. Checkpoint - Verify scraper and scheduler
  - Ensure all tests pass, ask the user if questions arise.


- [ ] 8. Implement email notifier
  - [ ] 8.1 Create `src/cheap_travel_finder/email_notifier.py`
    - Implement `EmailNotifier` class with `__init__(env: EnvConfig)` storing sender, password, recipients
    - Implement `is_configured` property that returns `True` only if sender, password, and recipients are all present
    - Implement `send_report(route_summaries, top_flights)` that composes and sends the HTML email
    - Connect to Gmail SMTP on port 587 with STARTTLS encryption
    - Authenticate with sender email and App Password
    - Send to all configured recipients
    - Log error and return without crashing on any SMTP failure (connection, auth, timeout)
    - Log warning and skip if not configured
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

  - [ ] 8.2 Implement HTML email template in `email_notifier.py`
    - Implement `_build_html(route_summaries, top_flights)` method with inline CSS
    - Include header with "✈️ CheapTravelFinder — Daily Price Report" and scrape timestamp
    - Include price summary table per route: cheapest price, airline, stops, duration
    - Include day-over-day price change as absolute amount and percentage
    - Include trend direction with arrow symbols: ↑ (rising), ↓ (falling), → (stable)
    - Apply color coding: green (#28a745) for decreases, red (#dc3545) for increases, gray (#6c757d) for stable
    - Include "Top 5 Cheapest Flights" section per route with airline, price, stops, duration, departure/arrival times
    - Include route details (origin, destination, dates) in each section
    - Implement `_find_cheapest_price(route_summaries)` for the email subject line
    - Subject line format: "✈️ Flight Deals — Cheapest: $XXX"
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6_

  - [ ]* 8.3 Write property test for HTML report content completeness (Property 4)
    - **Property 4: HTML report content completeness**
    - Generate random route summaries with origin, destination, dates, cheapest price, airline, stops, duration, trend direction, and day-over-day change. Build HTML and assert it contains: a section for each route, the cheapest price and airline name, the scrape timestamp, and route origin/destination. Assert subject line contains the overall cheapest price.
    - **Validates: Requirements 3.1, 4.1, 4.6**

  - [ ]* 8.4 Write property test for top 5 cheapest selection (Property 5)
    - **Property 5: Top 5 cheapest flights selection**
    - Generate random lists of PriceRecords (≥5 records) for a route. Extract top 5 cheapest. Assert exactly 5 records returned, sorted by price ascending, and all are the 5 lowest-priced records.
    - **Validates: Requirements 4.2**

  - [ ]* 8.5 Write unit tests for email notifier
    - Test send_report with mocked SMTP server succeeds
    - Test send_report logs error on SMTP connection failure without crashing
    - Test send_report logs error on authentication failure without crashing
    - Test send_report skips when not configured (no credentials)
    - Test SMTP connection uses port 587 and STARTTLS
    - Test email sent to all configured recipients
    - Test arrow symbol mapping: rising→↑, falling→↓, stable→→
    - Test color code mapping: decrease→green, increase→red, stable→gray
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7, 4.4, 4.5_

- [ ] 9. Update trend reporter for V2
  - [ ] 9.1 Add day-over-day computation to `src/cheap_travel_finder/reporter.py`
    - Implement `day_over_day_change(route)` method returning `tuple[Decimal, Decimal] | None`
    - Compute absolute change: `today_cheapest - yesterday_cheapest`
    - Compute percentage change: `(today - yesterday) / yesterday * 100`
    - Return `None` if fewer than 2 days of data exist
    - Use the cheapest flight price per day for comparison
    - _Requirements: 10.3, 10.4_

  - [ ]* 9.2 Write property test for day-over-day price change (Property 6)
    - **Property 6: Day-over-day price change computation**
    - Generate random pairs of positive Decimal prices (yesterday, today). Compute expected absolute and percentage change. Assert `day_over_day_change` returns matching values. For routes with <2 days of data, assert `None`.
    - **Validates: Requirements 4.3, 10.3, 10.4**

  - [ ]* 9.3 Write unit tests for updated reporter
    - Test day_over_day_change with known price values
    - Test day_over_day_change returns None with insufficient data (0 or 1 day)
    - Test day_over_day_change with same price both days (0 change, 0%)
    - _Requirements: 10.3, 10.4_

- [ ] 10. Checkpoint - Verify email notifier and reporter
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 11. Update CLI with V2 commands and rich output
  - [ ] 11.1 Update `src/cheap_travel_finder/cli.py` with rich terminal output
    - Replace plain `click.echo` output with `rich` library: `Console`, `Table`, `Progress`
    - Update `scrape_now` command to use GoogleFlightsScraper via registry and display rich progress bar during scraping and rich summary table after completion
    - Update `report` command to display rich formatted tables with colored trend indicators (green for falling, red for rising)
    - Display errors in red with affected route clearly identified
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 7.5_

  - [ ] 11.2 Add `email-report` CLI command
    - Implement `email_report` command that runs a scraping cycle with `send_email=True`
    - Wire EmailNotifier into the command: load env, create notifier, pass to scheduler
    - Display rich progress during scraping and email sending
    - _Requirements: 7.1_

  - [ ] 11.3 Add `setup-scheduler` CLI command
    - Implement `setup_scheduler` command with `--time` option (default "08:00")
    - Execute the PowerShell script `setup_scheduler.ps1` with the specified time parameter
    - Display result (success or error) with rich formatting
    - _Requirements: 7.2, 7.3_

  - [ ]* 11.4 Write unit tests for V2 CLI commands
    - Test `email-report` command wiring (mocked scraper and email notifier)
    - Test `setup-scheduler` command with default and custom time
    - Test `scrape-now` uses GoogleFlightsScraper (not legacy scrapers)
    - Test rich output contains expected table headers and colored text
    - _Requirements: 7.1, 7.2, 7.5_

- [ ] 12. Create Windows Task Scheduler scripts
  - [ ] 12.1 Create `run_daily.bat` batch script
    - Set `@echo off` and `cd /d "%~dp0"` to use script directory as working directory
    - Activate the Python virtual environment via `.venv\Scripts\activate.bat`
    - Execute `python -m cheap_travel_finder email-report`
    - Redirect stdout and stderr to a timestamped log file in `logs/` directory
    - _Requirements: 5.1, 5.4, 5.6_

  - [ ] 12.2 Create `setup_scheduler.ps1` PowerShell script
    - Accept `-Time` parameter (default "08:00") and `-TaskName` parameter (default "CheapTravelFinder-DailyScrape")
    - Create a scheduled task action pointing to `run_daily.bat` with working directory set to script root
    - Create a daily trigger at the specified time
    - Register the scheduled task with a descriptive name
    - Run without requiring an open terminal window (background execution)
    - _Requirements: 5.2, 5.3, 5.5, 5.6_

  - [ ]* 12.3 Write smoke tests for scheduler scripts
    - Test `run_daily.bat` exists and contains venv activation and python command
    - Test `setup_scheduler.ps1` exists and contains `Register-ScheduledTask`
    - _Requirements: 5.1, 5.2_

- [ ] 13. Create GitHub Actions daily workflow
  - [ ] 13.1 Create `.github/workflows/daily-scrape.yml`
    - Configure cron schedule: `'0 12 * * *'` (daily at 12:00 UTC)
    - Add `workflow_dispatch` trigger for manual runs
    - Set up Python 3.12 and install dependencies from `requirements.txt`
    - Run `python -m cheap_travel_finder email-report` with email secrets from repository secrets (GMAIL_ADDRESS, GMAIL_APP_PASSWORD, EMAIL_RECIPIENTS)
    - Commit updated price data files back to the repository using `github-actions[bot]` identity
    - Use conventional commit message: `chore(data): update daily price data`
    - Skip commit if no data changes (use `git diff --cached --quiet`)
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

  - [ ]* 13.2 Write smoke test for GitHub Actions workflow
    - Test `.github/workflows/daily-scrape.yml` exists
    - Test workflow contains cron trigger and git commit step
    - _Requirements: 6.1, 6.2_

- [ ] 14. Checkpoint - Verify CLI, scripts, and workflow
  - Ensure all tests pass, ask the user if questions arise.


- [ ] 15. Update tests and fixtures for V2
  - [ ] 15.1 Update `tests/conftest.py` with V2 fixtures
    - Update `sample_price_record` fixture to include new optional fields (stops, duration, departure_time, arrival_time)
    - Add `sample_price_record_legacy` fixture without optional fields (backward compat testing)
    - Add `mock_google_flights_scraper` fixture returning a mock GoogleFlightsScraper
    - Add `email_notifier` fixture with mocked SMTP
    - Add `env_config_with_email` fixture with email credentials set
    - Update `mock_scraper_class` to return `list[PriceRecord]` instead of single `PriceRecord`
    - _Requirements: 1.3, 2.1, 3.1_

  - [ ] 15.2 Update existing tests for V2 compatibility
    - Update `tests/test_models.py` for new PriceRecord fields
    - Update `tests/test_store.py` for records with new fields
    - Update `tests/test_reporter.py` for day-over-day method
    - Update `tests/test_scheduler.py` for list[PriceRecord] return type and email integration
    - Update `tests/test_registry.py` for GoogleFlightsScraper registration
    - _Requirements: 2.1, 2.2, 1.3, 10.3_

  - [ ]* 15.3 Write integration test for V2 end-to-end flow
    - Test full flow: load config → create registry with GoogleFlightsScraper (mocked fast-flights) → run scraping cycle → verify store has multiple records per route → generate report with day-over-day → compose email (mocked SMTP)
    - _Requirements: 1.1, 1.7, 3.1, 10.2, 10.3_

  - [ ]* 15.4 Write smoke tests for V2 project structure
    - Test `.env.example` documents GMAIL_ADDRESS, GMAIL_APP_PASSWORD, EMAIL_RECIPIENTS
    - Test `requirements.txt` includes `fast-flights` and `rich`, does NOT include `playwright`
    - Test `run_daily.bat` exists
    - Test `setup_scheduler.ps1` exists
    - Test `.github/workflows/daily-scrape.yml` exists
    - Test GoogleFlightsScraper is a subclass of BaseScraper
    - _Requirements: 8.4, 11.1, 5.1, 5.2, 6.1_

- [ ] 16. Update README.md for V2
  - [ ] 16.1 Rewrite `README.md` with V2 features
    - Update badges: replace Playwright badge with fast-flights and rich badges
    - Update project description to mention Google Flights, email reports, and zero-maintenance scheduling
    - Update architecture diagram (mermaid) to show GoogleFlightsScraper, EmailNotifier, Task Scheduler, and GitHub Actions
    - Update "How a daily scrape works" section to describe fast-flights flow instead of Playwright
    - Update project structure tree with new files (email_notifier.py, google_flights.py, run_daily.bat, setup_scheduler.ps1, daily-scrape.yml)
    - Mark browser.py, avianca.py, copa.py as deprecated in the structure
    - Update Setup section: remove `playwright install chromium` step, add email configuration instructions (Gmail App Password setup)
    - Update Configuration section: add email environment variables table, update config.yaml example with `airlines: [GF]`
    - Update Usage section: add `email-report` and `setup-scheduler` commands with examples
    - Update "Adding a New Scraper" section to note that GoogleFlightsScraper covers all airlines
    - Add "🤖 Automation" section explaining Windows Task Scheduler setup and GitHub Actions
    - Update Tech Stack table: replace Playwright with fast-flights, add rich, add Gmail SMTP
    - Add "What's New in V2" section at the top highlighting key changes
    - _Requirements: 8.4, 11.5_

- [ ] 17. Final verification and cleanup
  - [ ] 17.1 Run full test suite and fix any issues
    - Execute `pytest -v` and ensure all tests pass
    - Execute `ruff check src/ tests/` and fix any linting issues
    - Execute `mypy src/ --ignore-missing-imports` and fix any type errors
    - _Requirements: 11.1, 11.5_

  - [ ] 17.2 Deprecate legacy scraper files
    - Add deprecation docstrings to `src/cheap_travel_finder/browser.py`, `src/cheap_travel_finder/scrapers/avianca.py`, and `src/cheap_travel_finder/scrapers/copa.py`
    - Mark them as deprecated in favor of GoogleFlightsScraper
    - _Requirements: 1.3, 1.6_

- [ ] 18. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 19. Git commit, version tag, and push
  - [ ] 19.1 Stage and commit V2 changes
    - Stage all modified and new files (excluding .env, data/, logs/ per .gitignore)
    - Create commits with conventional commit messages grouped by logical change:
      - `feat(models): add optional flight detail fields to PriceRecord`
      - `feat(scraper): replace Playwright scrapers with GoogleFlightsScraper via fast-flights`
      - `feat(email): add Gmail SMTP email notifier with HTML reports`
      - `feat(cli): add email-report and setup-scheduler commands with rich output`
      - `feat(scheduler): add Windows Task Scheduler and GitHub Actions automation`
      - `chore(deps): replace playwright with fast-flights and add rich`
      - `docs: update README with V2 features and automation guide`
      - `test: add V2 property tests, unit tests, and smoke tests`
    - _Requirements: (git conventions)_

  - [ ] 19.2 Create version tag and push
    - Create annotated tag: `git tag -a v0.2.0 -m "feat: V2 — Google Flights scraping, email reports, and daily automation"`
    - Push branch with upstream tracking: `git push -u origin feat/v2-flights-email-automation`
    - Push tag: `git push origin v0.2.0`
    - _Requirements: (version bump)_

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate the 8 universal correctness properties defined in the design
- Unit tests validate specific examples and edge cases
- This is an upgrade to an existing Python 3.12+ codebase — tasks modify existing files where appropriate
- Legacy scrapers (Avianca, Copa) and browser.py are deprecated but kept for reference
- All email functionality is optional — the system works without email credentials configured
- The `fast-flights` library requires no API key, browser, or paid service
