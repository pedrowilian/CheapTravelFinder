# Testing Conventions

These conventions apply to all tests in the CheapTravelFinder project.

## Test Framework

- Use `pytest` as the test runner.
- Use `hypothesis` for property-based tests.
- Use `pytest-asyncio` for async test functions (configured with `asyncio_mode = auto`).
- Use `pytest-mock` (`mocker` fixture) for mocking.

## Property-Based Tests (Hypothesis)

- Write one Hypothesis test per correctness property defined in the design document.
- Tag every property test with `@pytest.mark.property`.
- Include a docstring linking to the property: `"""Property 1: Price record store round-trip. Validates: Requirements 1.3, 5.1"""`.
- Use `@given(...)` with custom strategies that generate valid domain objects.
- Set `@settings(max_examples=100)` minimum for each property test.
- Write focused strategies that constrain inputs to the valid domain space:
  - IATA codes: 3-letter uppercase alpha strings.
  - Dates: reasonable date ranges (not year 9999).
  - Prices: positive `Decimal` values with 2 decimal places.
  - Currency: valid ISO 4217 codes (use a small fixed set like `["USD", "BRL", "CRC"]`).
- Do not mock core logic in property tests. Test real implementations.
- If a property test fails, triage the counterexample before changing the test.

## Unit Tests

- Place unit tests in `tests/` mirroring the source structure: `tests/test_models.py`, `tests/test_store.py`, etc.
- Place scraper-specific tests in `tests/test_scrapers/`.
- Use descriptive test names: `test_price_record_csv_round_trip_with_known_values`.
- Test one behavior per test function.
- Cover:
  - Happy path with known inputs and expected outputs.
  - Edge cases: empty inputs, boundary values, single-element collections.
  - Error conditions: invalid input, missing files, corrupted data.

## Fixtures

- Define shared fixtures in `tests/conftest.py`:
  - `tmp_data_dir`: temporary directory for `PriceStore` tests (use `tmp_path`).
  - `sample_price_record`: a known `PriceRecord` instance for deterministic tests.
  - `sample_route_config`: a known `RouteConfig` for route-based tests.
  - `mock_scraper_class`: a concrete `BaseScraper` subclass that returns canned data.
  - `price_store`: a `PriceStore` initialized with `tmp_path`.
  - `populated_store`: a `PriceStore` pre-loaded with sample records for reporter tests.
- Use `tmp_path` (pytest built-in) for all tests that write to disk. Never write to the real `data/` or `logs/` directories.
- Use `tmp_path_factory` for session-scoped fixtures if needed.

## Mock Scrapers

- Create mock scraper classes that extend `BaseScraper` and return predetermined `PriceRecord` values.
- For failure testing, create mock scrapers that raise `ScraperError`.
- Use `pytest-mock` to patch Playwright browser interactions in scraper unit tests.
- Provide mock HTML fixtures for testing scraper parsing logic without network access.

## Test Markers

- `@pytest.mark.property` — Property-based tests (Hypothesis).
- `@pytest.mark.integration` — Tests that wire multiple real components together.
- `@pytest.mark.smoke` — Quick sanity checks on project structure and files.
- Run specific categories: `pytest -m property`, `pytest -m integration`, `pytest -m smoke`.

## Async Tests

- Use `async def test_...` for any test calling async code.
- `pytest-asyncio` with `asyncio_mode = auto` handles event loop setup automatically.
- Do not manually create event loops in tests.

## Assertions

- Use plain `assert` statements (pytest rewrites them for clear failure messages).
- For floating-point or `Decimal` comparisons, use exact equality since we use `Decimal` for prices.
- For collection comparisons, prefer `assert set(result) == set(expected)` when order doesn't matter, or `assert result == expected` when it does.

## Test Data

- Do not use real airline data or live URLs in tests.
- Use deterministic, reproducible test data for unit tests.
- Let Hypothesis generate random data for property tests.
- Keep test data minimal: only include fields relevant to the behavior under test.
