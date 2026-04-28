# Requirements Document

## Introduction

V2 upgrade of CheapTravelFinder that replaces Playwright-based airline scrapers with the `fast-flights` library for Google Flights scraping, adds automated daily email reports via Gmail SMTP, and provides zero-maintenance scheduling via Windows Task Scheduler (with optional GitHub Actions). The system requires no paid APIs, no GitHub Secrets for local execution, and runs entirely from the user's Windows machine after initial setup.

## Glossary

- **Flight_Scraper**: The module that uses the `fast-flights` library to query Google Flights via Protobuf encoding, returning structured flight data (prices, airlines, stops, duration, departure/arrival times) without requiring a browser or API key.
- **Email_Notifier**: The module that composes and sends HTML email reports using Python's built-in `smtplib` and `email.mime` libraries via Gmail SMTP with an App Password.
- **Price_Store**: The existing append-only storage system that persists PriceRecords in CSV and JSONL formats.
- **Trend_Reporter**: The existing module that computes price direction, min/max/current prices, and historical trends from stored records.
- **Task_Scheduler**: The Windows Task Scheduler integration that executes the daily scraping and email cycle via a batch script without requiring an open terminal.
- **GitHub_Actions_Workflow**: An optional CI/CD workflow that runs the scraping cycle on a cron schedule in the cloud and commits price data back to the repository.
- **Route_Config**: A configuration entry specifying origin, destination, outbound date, return date, and optional airline filter for a flight search.
- **Price_Record**: An enhanced data model representing a single flight option with airline, price, stops, duration, and departure/arrival times.
- **CLI**: The Click-based command-line interface that provides commands for scraping, reporting, email sending, and scheduler setup.

## Requirements

### Requirement 1: Google Flights Scraping via fast-flights

**User Story:** As a user, I want to scrape flight prices from Google Flights using the `fast-flights` library, so that I can get prices from all airlines in a single query without needing a browser, API key, or paid service.

#### Acceptance Criteria

1. WHEN a scrape is initiated for a configured route, THE Flight_Scraper SHALL query Google Flights using the `fast-flights` library with the route's origin, destination, outbound date, and return date.
2. WHEN Google Flights returns results, THE Flight_Scraper SHALL extract the airline name, price in the configured currency, number of stops, total duration, and departure/arrival times for each flight option.
3. THE Flight_Scraper SHALL implement the existing BaseScraper interface so that it integrates with the Scraper Registry without modifying core architecture.
4. WHEN a round-trip route is configured, THE Flight_Scraper SHALL pass two FlightData objects (outbound and return) to the `fast-flights` library to retrieve round-trip pricing.
5. IF the `fast-flights` library raises an exception or returns no results, THEN THE Flight_Scraper SHALL raise a ScraperError with a descriptive message including the route and the original exception.
6. THE Flight_Scraper SHALL operate without requiring any API key, browser installation, or paid service dependency.
7. WHEN multiple flight options are returned for a single route, THE Flight_Scraper SHALL store each option as a separate Price_Record in the Price_Store.

### Requirement 2: Enhanced Price Record Model

**User Story:** As a user, I want flight records to include stops, duration, and departure/arrival times, so that I can make informed decisions beyond just price.

#### Acceptance Criteria

1. THE Price_Record SHALL include the following additional fields: number of stops (integer), total flight duration (string), departure time (string), and arrival time (string).
2. THE Price_Record SHALL maintain backward compatibility with existing CSV and JSONL storage formats by appending new fields as additional columns and JSON keys.
3. WHEN a Price_Record is serialized to JSONL, THE Price_Record SHALL include all fields including stops, duration, departure time, and arrival time.
4. WHEN a Price_Record is deserialized from JSONL that lacks the new fields, THE Price_Record SHALL default stops to None, duration to None, departure time to None, and arrival time to None.
5. FOR ALL valid Price_Records, serializing to JSONL and deserializing back SHALL produce an equivalent Price_Record (round-trip property).

### Requirement 3: Email Notification via Gmail SMTP

**User Story:** As a user, I want to receive a daily HTML email report with flight prices, so that I can track deals without manually running the tool.

#### Acceptance Criteria

1. WHEN a scraping cycle completes, THE Email_Notifier SHALL compose an HTML email containing a price summary table for each configured route.
2. THE Email_Notifier SHALL send the email to all recipients configured in the environment file (default: pedrowbevilacqua@gmail.com and nclsilvasouza@gmail.com).
3. THE Email_Notifier SHALL authenticate with Gmail SMTP using an App Password stored in the local `.env` file.
4. THE Email_Notifier SHALL use Python's built-in `smtplib` and `email.mime` modules without requiring any additional paid service or external API.
5. IF the SMTP connection fails or authentication is rejected, THEN THE Email_Notifier SHALL log the error with a descriptive message and continue execution without crashing.
6. IF no email credentials are configured in the `.env` file, THEN THE Email_Notifier SHALL skip email sending and log a warning indicating that email is not configured.
7. THE Email_Notifier SHALL connect to Gmail SMTP on port 587 with STARTTLS encryption.

### Requirement 4: HTML Email Report Content

**User Story:** As a user, I want the email report to be visually appealing and informative, so that I can quickly identify the best deals and price trends.

#### Acceptance Criteria

1. THE Email_Notifier SHALL include a price summary table per route showing the current cheapest price, airline, number of stops, and duration.
2. THE Email_Notifier SHALL include a "Top 5 Cheapest Flights" section listing the five lowest-priced options with airline name, price, stops, duration, and departure/arrival times.
3. WHEN historical price data exists for a route, THE Email_Notifier SHALL display the price change since the previous day as both an absolute amount and a percentage.
4. THE Email_Notifier SHALL display trend direction using arrow symbols: ↑ for price increase, ↓ for price decrease, → for stable price.
5. THE Email_Notifier SHALL apply color coding in the HTML: green (#28a745) for price decreases, red (#dc3545) for price increases, and gray (#6c757d) for stable prices.
6. THE Email_Notifier SHALL include the scrape timestamp, route details (origin, destination, dates), and a subject line containing the cheapest price found.

### Requirement 5: Windows Task Scheduler Automation

**User Story:** As a user, I want the scraping and email cycle to run automatically every day on my Windows machine without keeping a terminal open, so that the system is zero-maintenance after initial setup.

#### Acceptance Criteria

1. THE Task_Scheduler SHALL provide a batch script (`run_daily.bat`) that activates the Python virtual environment and executes the scraping and email cycle.
2. THE Task_Scheduler SHALL provide a PowerShell script (`setup_scheduler.ps1`) that registers a Windows Task Scheduler task to run `run_daily.bat` daily at a configurable time.
3. WHEN the scheduled task executes, THE Task_Scheduler SHALL run in the background without requiring an open terminal window.
4. THE Task_Scheduler SHALL log all output (stdout and stderr) to a timestamped log file in the `logs/` directory.
5. WHEN the PowerShell setup script is executed, THE Task_Scheduler SHALL default the daily execution time to 08:00 local time unless a different time is specified as a parameter.
6. THE Task_Scheduler SHALL use the current working directory as the project root when executing the batch script.

### Requirement 6: GitHub Actions Workflow (Optional Cloud Execution)

**User Story:** As a user, I want an optional GitHub Actions workflow that runs the scraping cycle in the cloud on a daily schedule, so that I have a backup execution method that does not depend on my local machine being powered on.

#### Acceptance Criteria

1. THE GitHub_Actions_Workflow SHALL run on a cron schedule configurable in the workflow file (default: daily at 12:00 UTC).
2. WHEN the workflow completes a scraping cycle, THE GitHub_Actions_Workflow SHALL commit updated price data files back to the repository.
3. WHERE email credentials are configured as repository secrets, THE GitHub_Actions_Workflow SHALL send the email report after scraping.
4. WHERE email credentials are not configured as repository secrets, THE GitHub_Actions_Workflow SHALL skip email sending and complete without error.
5. THE GitHub_Actions_Workflow SHALL use Python 3.12 and install project dependencies from `requirements.txt`.

### Requirement 7: CLI Commands for V2 Features

**User Story:** As a user, I want new CLI commands to send email reports on demand and set up the Windows scheduler, so that I can control the system easily from the terminal.

#### Acceptance Criteria

1. WHEN the `email-report` command is invoked, THE CLI SHALL execute a scraping cycle and send the email report immediately.
2. WHEN the `setup-scheduler` command is invoked, THE CLI SHALL execute the PowerShell script to register the Windows Task Scheduler task.
3. WHEN the `setup-scheduler` command is invoked with a `--time` option, THE CLI SHALL pass the specified time to the PowerShell script as the daily execution time.
4. THE CLI SHALL display rich terminal output with colors using the `rich` library for all commands including progress indicators during scraping and email sending.
5. WHEN the `scrape-now` command is invoked, THE CLI SHALL use the new Flight_Scraper (fast-flights) instead of the legacy Playwright scrapers.

### Requirement 8: Configuration Updates for V2

**User Story:** As a user, I want the configuration to support email settings and the new scraper without breaking existing functionality, so that I can upgrade smoothly.

#### Acceptance Criteria

1. THE EnvConfig SHALL support the following new environment variables: `GMAIL_ADDRESS` (sender email), `GMAIL_APP_PASSWORD` (Gmail App Password), and `EMAIL_RECIPIENTS` (comma-separated list of recipient emails).
2. THE EnvConfig SHALL treat all email-related environment variables as optional, defaulting to empty/None when not configured.
3. THE Route_Config SHALL support an optional `airlines_filter` field that limits results to specific airlines when set, and returns all airlines when omitted.
4. THE `.env.example` file SHALL document all new environment variables with descriptions and example values without containing real credentials.
5. WHEN the `EMAIL_RECIPIENTS` variable contains multiple addresses separated by commas, THE Email_Notifier SHALL send the report to each address.

### Requirement 9: Rich Terminal Output

**User Story:** As a user, I want the terminal output to be visually appealing with colors and formatting, so that the tool feels polished and portfolio-worthy.

#### Acceptance Criteria

1. WHEN a scraping cycle runs, THE CLI SHALL display a progress indicator showing which route is being scraped and the current status.
2. WHEN scraping completes, THE CLI SHALL display a summary table with route, cheapest price, airline, and trend direction using colored text (green for price drops, red for increases).
3. WHEN an error occurs during scraping, THE CLI SHALL display the error in red with the affected route and airline clearly identified.
4. THE CLI SHALL use the `rich` library for all formatted terminal output including tables, progress bars, and colored text.

### Requirement 10: Data Persistence and History

**User Story:** As a user, I want all scraped flight data to be stored persistently with full history, so that I can track price trends over time and the email reports can show day-over-day changes.

#### Acceptance Criteria

1. THE Price_Store SHALL continue using the existing append-only CSV and JSONL dual-storage format for all new Price_Records.
2. WHEN multiple flight options are stored from a single scrape, THE Price_Store SHALL assign the same `scraped_at` timestamp to all records from that scrape cycle.
3. THE Trend_Reporter SHALL compute day-over-day price change (absolute and percentage) for the cheapest flight on each route.
4. WHEN fewer than 2 days of data exist for a route, THE Trend_Reporter SHALL report the price change as "N/A" rather than computing an invalid comparison.

### Requirement 11: Zero External Dependencies Constraint

**User Story:** As a user, I want the entire system to work without any paid APIs, GitHub Secrets (for local execution), or external services beyond Gmail SMTP, so that it is truly free and self-contained.

#### Acceptance Criteria

1. THE Flight_Scraper SHALL use only the `fast-flights` library (free, no API key) for all flight data retrieval.
2. THE Email_Notifier SHALL use only Python's built-in `smtplib` and `email.mime` modules plus a Gmail App Password for email delivery.
3. THE system SHALL store all credentials exclusively in the local `.env` file, which is excluded from version control via `.gitignore`.
4. THE system SHALL not require any paid subscription, API key purchase, or third-party account beyond a free Gmail account for email sending.
5. THE system SHALL function fully on a Windows machine with Python 3.12+ installed, without requiring Docker, WSL, or Linux-specific tools.
