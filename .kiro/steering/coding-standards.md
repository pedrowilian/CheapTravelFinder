# Coding Standards

These conventions apply to all Python code in the CheapTravelFinder project.

## Type Hints

- Add type hints to every function signature: parameters and return types.
- Use modern Python 3.12+ syntax (`str | None` instead of `Optional[str]`, `list[str]` instead of `List[str]`).
- Use `from __future__ import annotations` only if needed for forward references.
- Run `mypy --strict` to verify type correctness.

## Async / Await

- Use `async def` for all I/O-bound operations: browser automation, file reads/writes in scrapers, and network calls.
- Use `asyncio.gather` when multiple independent async operations can run concurrently.
- Never use blocking I/O (`time.sleep`, synchronous `open()`) inside async functions. Use `asyncio.sleep` and async file libraries if needed.
- Synchronous helpers (pure computation, data transforms) stay as regular `def`.

## Pydantic Models

- Use Pydantic `BaseModel` for all data structures: `PriceRecord`, `RouteSummary`, `RouteConfig`, `AppConfig`.
- Use `pydantic-settings` `BaseSettings` for environment variable loading (`EnvConfig`).
- Add `field_validator` decorators for domain constraints (IATA codes, date ordering).
- Use `Decimal` for monetary values, never `float`.
- Prefer `model_dump()` and `model_validate()` over deprecated `.dict()` / `.parse_obj()`.

## Structured Logging

- Use Python's stdlib `logging` module. Do not use `print()` for operational output.
- Log messages must include structured context: airline, route, price, error type.
- Use appropriate log levels:
  - `DEBUG`: Internal state, variable values during development.
  - `INFO`: Successful scrapes, scheduler start/stop, config loaded.
  - `WARNING`: Corrupted data lines skipped, rate limiting detected.
  - `ERROR`: Scraper failures, missing config, file permission errors.
- Configure both `StreamHandler` (console) and `RotatingFileHandler` (file) in `logging_config.py`.

## Formatting and Linting

- Format all code with `ruff format`.
- Lint with `ruff check` using the rules configured in `pyproject.toml`: `["E", "F", "W", "I", "UP", "B", "SIM"]`.
- Maximum line length: 100 characters.
- Use `ruff check --fix` to auto-fix safe issues before committing.

## Imports

- Sort imports with `ruff` (isort rules via `"I"` selector).
- Group imports: stdlib, third-party, local. Separate each group with a blank line.
- Use absolute imports from `cheap_travel_finder` package (e.g., `from cheap_travel_finder.models import PriceRecord`).

## Error Handling

- Raise `ScraperError` for all scraper failures. Include airline, route, message, and original exception.
- Never silently swallow exceptions. At minimum, log them.
- Use specific exception types over bare `except Exception`.
- Validate inputs at boundaries (CLI args, config loading, scraper output) using Pydantic.

## Naming Conventions

- Classes: `PascalCase` (e.g., `PriceStore`, `BaseScraper`).
- Functions and variables: `snake_case` (e.g., `run_scraping_cycle`, `data_dir`).
- Constants: `UPPER_SNAKE_CASE` (e.g., `DEFAULT_SCHEDULE_HOUR`).
- Private methods: prefix with underscore (e.g., `_parse_price`).
- File names: `snake_case.py` matching the primary class or module purpose.
