# Implementation Plan: CheapTravelFinder

## Overview

Implement a Python CLI application that scrapes flight prices daily from airline websites, stores historical data in CSV + JSONL formats, and generates trend reports. The system uses a plugin-based scraper architecture with Playwright for browser automation, APScheduler for scheduling, and Pydantic v2 for configuration and validation. Implementation proceeds from project scaffolding through core models, storage, registry, scrapers, scheduler, reporter, CLI, and finally wiring everything together.

## Tasks

- [x] 1. Project scaffolding and environment setup
  - [x] 1.1 Create directory structure and initial files
    - Create `src/cheap_travel_finder/__init__.py`, `src/cheap_travel_finder/scrapers/__init__.py`, `tests/__init__.py`, `tests/test_scrapers/` directories
    - Create empty `data/.gitkeep` and `logs/.gitkeep` placeholder files
    - Create `config.yaml` with the initial GRU → SJO route configuration as defined in the design
    - _Requirements: 7.1, 7.4, 7.5_

  - [x] 1.2 Create `requirements.txt` with pinned dependencies
    - Include: `playwright==1.49.1`, `apscheduler==3.10.4`, `pydantic==2.10.6`, `pydantic-settings==2.7.1`, `click==8.1.8`, `pyyaml==6.0.2`
    - _Requirements: 7.1, 7.4_

  - [x] 1.3 Create `requirements-dev.txt` with pinned dev dependencies
    - Include: `pytest==8.3.4`, `hypothesis==6.122.3`, `pytest-asyncio==0.25.3`, `pytest-mock==3.14.0`, `ruff==0.9.7`, `mypy==1.15.0`
    - _Requirements: 7.1_

  - [x] 1.4 Create `.env.example` template file
    - Document all required and optional environment variables as defined in the design: `PROXY_URL`, `LOG_LEVEL`, `SCHEDULE_HOUR`, `SCHEDULE_MINUTE`, `DATA_DIR`, `LOG_DIR`
    - _Requirements: 4.3_

  - [x] 1.5 Create `.gitignore` file
    - Exclude `.env`, `data/`, `logs/`, `__pycache__/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `*.egg-info/`, `venv/`, `.venv/`
    - _Requirements: 7.2_

  - [x] 1.6 Create comprehensive `README.md`
    - Include: project overview, architecture diagram (mermaid), setup instructions (clone, venv, pip install, .env, playwright install), usage examples for all CLI commands (`run`, `scrape-now`, `report`, `validate-config`), how to add a new scraper, project structure overview
    - _Requirements: 7.3, 7.5, 9.3_

  - [x] 1.7 Create `pyproject.toml` with pytest and ruff configuration
    - Configure pytest markers (`property`, `integration`, `smoke`), `asyncio_mode = auto`
    - Configure ruff linting rules and target Python 3.12
    - _Requirements: 7.1_

  - [x] 1.8 Create Kiro steering files for project conventions
    - Create `.kiro/steering/coding-standards.md` with Python coding conventions: type hints everywhere, async/await for I/O, Pydantic models for data, structured logging, ruff formatting
    - Create `.kiro/steering/testing-conventions.md` with testing patterns: Hypothesis for properties, pytest fixtures, mock scrapers, tmp_path for storage tests
    - _Requirements: 7.3_

- [x] 2. Checkpoint - Verify project scaffolding
  - Ensure all project files are created and properly structured, ask the user if questions arise.

- [x] 3. Implement data models and configuration
  - [x] 3.1 Implement data models in `src/cheap_travel_finder/models.py`
    - Implement `PriceRecord` Pydantic model with all fields (airline, airline_name, origin, destination, outbound_date, return_date, price as Decimal, currency, scraped_at as UTC datetime)
    - Implement `to_csv_row()`, `csv_headers()`, `to_jsonl()`, `from_jsonl()` serialization methods
    - Implement `RouteSummary` Pydantic model with all fields (origin, destination, dates, min/max/current price, currency, direction, record_count, first_seen, last_seen)
    - Implement `ScraperError` exception class with airline, route, message, and original_error fields
    - _Requirements: 1.3, 5.5, 6.1_

  - [x] 3.2 Implement configuration manager in `src/cheap_travel_finder/config.py`
    - Implement `EnvConfig(BaseSettings)` with pydantic-settings for `.env` loading (proxy_url, log_level, schedule_hour, schedule_minute, data_dir, log_dir)
    - Implement `RouteConfig(BaseModel)` with IATA code validation (3-letter alpha, uppercased), date validation, and airlines list
    - Implement `AppConfig(BaseModel)` with `routes: list[RouteConfig]`
    - Implement `load_config(config_path)` to load and validate YAML configuration
    - Implement `load_env()` to load and validate environment variables, exiting with descriptive error if required vars are missing
    - _Requirements: 3.1, 3.2, 3.4, 3.5, 3.6, 4.1, 4.2, 4.4_

  - [ ]* 3.3 Write property test for configuration YAML round-trip (Property 3)
    - **Property 3: Configuration YAML round-trip**
    - Generate random AppConfig instances with varying numbers of RouteConfig entries, valid IATA codes, valid date ranges, and airline lists. Serialize to YAML and load back, asserting equality.
    - **Validates: Requirements 3.1, 3.2**

  - [ ]* 3.4 Write property test for route configuration validation (Property 4)
    - **Property 4: Route configuration validation**
    - Generate random RouteConfigs with both valid and invalid fields (bad IATA codes, missing fields, outbound after return). Assert valid configs pass and invalid configs raise errors identifying the specific field.
    - **Validates: Requirements 3.4, 3.5**

  - [ ]* 3.5 Write unit tests for models and configuration
    - Test PriceRecord CSV serialization with known values
    - Test ScraperError formatting
    - Test config loading from a known YAML file
    - Test missing config file error
    - Test invalid YAML syntax error
    - Test missing required env var exits with descriptive message
    - _Requirements: 1.3, 3.1, 3.4, 3.5, 4.4_

- [x] 4. Implement price store
  - [x] 4.1 Implement price store in `src/cheap_travel_finder/store.py`
    - Implement `PriceStore.__init__(data_dir)` that auto-creates the data directory if it doesn't exist
    - Implement `store(record)` that appends a PriceRecord to both `prices.csv` (with headers on first write) and `prices.jsonl`
    - Implement `query(airline, origin, destination, start_date, end_date)` that reads from JSONL and filters by all specified criteria
    - Implement `get_all()` that returns all stored PriceRecords from JSONL
    - Handle corrupted JSONL lines by logging a warning and skipping them
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

  - [ ]* 4.2 Write property test for price record store round-trip (Property 1)
    - **Property 1: Price record store round-trip**
    - Generate random valid PriceRecords, store them, read all back, and assert the original record is present with all fields equal.
    - **Validates: Requirements 1.3, 5.1**

  - [ ]* 4.3 Write property test for query filter correctness (Property 5)
    - **Property 5: Query filter correctness**
    - Generate random sets of PriceRecords and random filter combinations. Assert every returned record matches all filters, and every matching record in the store is returned.
    - **Validates: Requirements 5.2**

  - [ ]* 4.4 Write property test for append-only storage invariant (Property 6)
    - **Property 6: Append-only storage invariant**
    - Generate random sequences of PriceRecords, store them one at a time, and after each store verify all previously stored records are still present and unchanged.
    - **Validates: Requirements 5.4**

  - [ ]* 4.5 Write unit tests for price store
    - Test empty store returns empty list on query
    - Test corrupted JSONL line is skipped with warning
    - Test auto-creation of data directory
    - Test CSV headers are written on first write only
    - _Requirements: 5.1, 5.2, 5.3_

- [x] 5. Checkpoint - Verify models, config, and store
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement trend reporter
  - [x] 6.1 Implement trend reporter in `src/cheap_travel_finder/reporter.py`
    - Implement `TrendReporter.__init__(store)` taking a PriceStore instance
    - Implement `summary(route)` returning a RouteSummary with min, max, current price, direction, record count, first/last seen
    - Implement `history(route)` returning PriceRecords sorted by scraped_at ascending
    - Implement `compute_direction(records)` returning 'rising', 'falling', 'stable', or 'insufficient_data' based on last 7 days of records
    - _Requirements: 6.1, 6.2, 6.3, 6.4_

  - [ ]* 6.2 Write property test for trend summary correctness (Property 7)
    - **Property 7: Trend summary min/max/current correctness**
    - Generate random non-empty lists of PriceRecords for a route. Assert min_price equals the minimum, max_price equals the maximum, and current_price equals the price of the record with the latest scraped_at.
    - **Validates: Requirements 6.1**

  - [ ]* 6.3 Write property test for price history ordering (Property 8)
    - **Property 8: Price history chronological ordering**
    - Generate random sets of PriceRecords with random timestamps. Assert the history output is sorted by scraped_at ascending.
    - **Validates: Requirements 6.2**

  - [ ]* 6.4 Write property test for price direction computation (Property 9)
    - **Property 9: Price direction computation**
    - Generate random lists of 2+ PriceRecords within a 7-day window. Assert direction is 'rising' if latest > earliest, 'falling' if latest < earliest, 'stable' if equal. For lists with <2 records, assert 'insufficient_data'.
    - **Validates: Requirements 6.3, 6.4**

  - [ ]* 6.5 Write unit tests for trend reporter
    - Test insufficient data edge case (0 and 1 records)
    - Test all-same-price returns 'stable'
    - Test summary with known price values
    - _Requirements: 6.1, 6.3, 6.4_

- [x] 7. Implement scraper registry and base scraper
  - [x] 7.1 Implement base scraper interface in `src/cheap_travel_finder/scrapers/base.py`
    - Implement `BaseScraper` abstract class with `airline_name` property, `airline_code` property, `scrape(route)` async method, `setup()` and `teardown()` optional hooks
    - _Requirements: 2.2_

  - [x] 7.2 Implement scraper registry in `src/cheap_travel_finder/registry.py`
    - Implement `ScraperRegistry.register(scraper_class)` that validates the class implements BaseScraper before accepting
    - Implement `get_scrapers_for_route(route)` that returns scraper instances for airlines configured on the route
    - Implement `get_all_scrapers()` returning all registered scraper classes keyed by airline_code
    - Implement `validate_scraper(scraper_class)` that checks for required methods and properties
    - _Requirements: 2.1, 2.2, 2.3, 9.1, 9.4_

  - [ ]* 7.3 Write property test for registry dynamic scraper inclusion (Property 10)
    - **Property 10: Registry dynamic scraper inclusion**
    - Generate random mock scraper classes that correctly implement BaseScraper. Register them and assert get_scrapers_for_route returns instances when the route includes that airline_code.
    - **Validates: Requirements 2.3**

  - [ ]* 7.4 Write property test for registry interface validation (Property 11)
    - **Property 11: Registry interface validation**
    - Generate random classes with and without the BaseScraper interface (missing methods/properties). Assert invalid classes raise validation errors and valid classes register successfully.
    - **Validates: Requirements 9.4**

  - [ ]* 7.5 Write unit tests for scraper registry
    - Test duplicate registration handling
    - Test get_scrapers_for_route with unknown airline code returns empty
    - Test registration of a valid scraper class
    - _Requirements: 2.1, 2.3, 9.1_

- [x] 8. Checkpoint - Verify reporter and registry
  - Ensure all tests pass, ask the user if questions arise.

- [x] 9. Implement browser pool and airline scrapers
  - [x] 9.1 Implement Playwright browser pool in `src/cheap_travel_finder/browser.py`
    - Implement async context manager for browser lifecycle (launch headless Chromium, create browser context, close on exit)
    - Support optional proxy configuration from EnvConfig
    - _Requirements: 1.1, 1.2_

  - [x] 9.2 Implement Avianca scraper in `src/cheap_travel_finder/scrapers/avianca.py`
    - Implement `AviancaScraper(BaseScraper)` with `airline_name = "Avianca"`, `airline_code = "AV"`
    - Implement `scrape(route)` that navigates to Avianca's flight search, enters route details, extracts the cheapest price, and returns a PriceRecord
    - Handle page load timeouts, missing elements, and price parsing failures by raising ScraperError
    - _Requirements: 2.4, 1.3, 8.2, 8.3_

  - [x] 9.3 Implement Copa Airlines scraper in `src/cheap_travel_finder/scrapers/copa.py`
    - Implement `CopaScraper(BaseScraper)` with `airline_name = "Copa Airlines"`, `airline_code = "CM"`
    - Implement `scrape(route)` that navigates to Copa's flight search, enters route details, extracts the cheapest price, and returns a PriceRecord
    - Handle page load timeouts, missing elements, and price parsing failures by raising ScraperError
    - _Requirements: 2.5, 1.3, 8.2, 8.3_

  - [x] 9.4 Register both scrapers in `src/cheap_travel_finder/scrapers/__init__.py`
    - Import and register AviancaScraper and CopaScraper with the ScraperRegistry
    - Provide a `get_default_registry()` function that returns a pre-configured registry
    - _Requirements: 2.1, 2.3_

  - [ ]* 9.5 Write unit tests for scrapers with mock HTML
    - Test Avianca scraper price extraction from mock page HTML
    - Test Copa scraper price extraction from mock page HTML
    - Test scraper error handling for timeout, missing element, and parse failure scenarios
    - _Requirements: 2.4, 2.5, 8.2, 8.3_

- [x] 10. Implement scheduler and logging
  - [x] 10.1 Implement logging setup in `src/cheap_travel_finder/logging_config.py`
    - Configure stdlib logging with both console handler (StreamHandler) and rotating file handler (RotatingFileHandler)
    - Support configurable log level from EnvConfig
    - Configure log directory auto-creation
    - _Requirements: 8.1, 8.2, 8.3, 8.4_

  - [x] 10.2 Implement scraping scheduler in `src/cheap_travel_finder/scheduler.py`
    - Implement `ScrapingScheduler.__init__(config, env, registry, store)` wiring all components
    - Implement `run_scraping_cycle()` that iterates all routes, gets scrapers for each route, calls scrape, stores successful results, logs failures, and logs a summary if all scrapers fail
    - Implement `start()` that configures APScheduler with a cron trigger at the configured hour/minute
    - Implement `stop()` for graceful shutdown
    - Log start/end time of each scraping run
    - _Requirements: 1.1, 1.2, 1.4, 1.5, 8.1_

  - [ ]* 10.3 Write property test for scraping cycle completeness (Property 2)
    - **Property 2: Scraping cycle completeness despite failures**
    - Generate random sets of routes and scrapers with random failure injection. Assert every (scraper, route) pair is attempted exactly once and all non-failing pairs produce stored PriceRecords.
    - **Validates: Requirements 1.2, 1.4**

  - [ ]* 10.4 Write unit tests for scheduler
    - Test run_scraping_cycle logs failures and continues
    - Test all-scrapers-fail logs summary
    - Test successful scrape stores PriceRecord
    - _Requirements: 1.1, 1.4, 1.5, 8.1_

- [x] 11. Implement CLI entry point
  - [x] 11.1 Implement CLI commands in `src/cheap_travel_finder/cli.py`
    - Implement `cli` Click group with project description
    - Implement `run` command that starts the scheduler for daily scraping
    - Implement `scrape_now` command that runs a single scraping cycle immediately
    - Implement `report` command with `--route` option (ORIGIN-DEST format) that displays price trend summaries
    - Implement `validate_config` command that validates config.yaml and .env, printing results
    - Wire all components together: load config, load env, setup logging, create registry, create store, create reporter/scheduler as needed
    - _Requirements: 1.1, 3.1, 6.1, 6.2_

  - [ ]* 11.2 Write unit tests for CLI commands
    - Test `validate-config` with valid and invalid config files
    - Test `report` output formatting
    - Test `scrape-now` invokes a scraping cycle (with mocked scrapers)
    - _Requirements: 1.1, 6.1_

- [x] 12. Checkpoint - Verify full implementation
  - Ensure all tests pass, ask the user if questions arise.

- [x] 13. Integration, hooks, and final polish
  - [x] 13.1 Create `tests/conftest.py` with shared fixtures
    - Create fixtures for: tmp data directory, sample PriceRecords, sample RouteConfig, mock scraper classes, PriceStore with tmp_path, pre-populated store for reporter tests
    - _Requirements: 7.1_

  - [x] 13.2 Write integration tests for end-to-end flow
    - Test full flow: load config → create registry → run mock scraping cycle → verify store has records → generate report
    - Test CLI `validate-config` command with real config file
    - _Requirements: 1.1, 1.2, 1.3, 5.1, 6.1_

  - [x] 13.3 Write smoke tests for project structure
    - Test `.env.example` exists and documents all variables
    - Test `requirements.txt` has pinned versions (contains `==`)
    - Test `.gitignore` excludes expected patterns (`.env`, `data/`, `logs/`)
    - Test `README.md` contains required sections (Setup, Usage, Architecture, Adding a Scraper)
    - _Requirements: 4.3, 7.1, 7.2, 7.3_

  - [x] 13.4 Create Kiro hooks for automated quality checks
    - Create a hook that runs `ruff check` on Python file edits for instant lint feedback
    - Create a hook that runs `pytest` after task completion to verify nothing is broken
    - _Requirements: 7.1_

  - [x] 13.5 Run full test suite and fix any issues
    - Execute `pytest -v` and ensure all tests pass
    - Execute `ruff check src/ tests/` and fix any linting issues
    - Execute `mypy src/` and fix any type errors
    - _Requirements: 7.1_

- [x] 14. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [-] 15. Git commit and push
  - [-] 15.1 Stage all files and create initial commit
    - Stage all project files (excluding .env, data/, logs/ per .gitignore)
    - Create commit with message: "feat: implement CheapTravelFinder flight price scraper"
    - _Requirements: 7.2_

  - [ ] 15.2 Push to remote repository
    - Push to a new branch `feat/cheap-flight-finder` with upstream tracking
    - _Requirements: 7.5_

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate the 11 universal correctness properties defined in the design
- Unit tests validate specific examples and edge cases
- The design uses Python 3.12+ — all code examples and implementations use Python
- Playwright browser installation (`playwright install chromium`) is needed before running scrapers
