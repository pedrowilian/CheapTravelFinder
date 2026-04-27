# Requirements Document

## Introduction

CheapTravelFinder is an automated flight price tracking system that scrapes airline websites daily to collect historical price data for configured routes. The system enables users to visualize price trends over time and make informed decisions about when to purchase tickets. It is designed to be configuration-driven, easily extensible to new airlines and routes, and portfolio-ready for GitHub.

## Glossary

- **Scraper**: A module that extracts flight price data from a specific airline website
- **Route**: A combination of origin airport, destination airport, outbound date, and return date
- **Price_Record**: A single data point containing the price, airline, route, and timestamp of when the price was captured
- **Scheduler**: The component responsible for triggering daily automated scraping runs
- **Price_Store**: The persistent storage layer that holds historical Price_Records
- **Scraper_Registry**: The component that manages available Scraper modules and their configurations
- **Configuration_Manager**: The component that loads and validates route parameters, schedules, and environment variables
- **Trend_Reporter**: The component that generates price trend summaries from historical Price_Records
- **Route_Config**: A structured definition of a flight route including origin, destination, outbound date, and return date

## Requirements

### Requirement 1: Automated Daily Price Scraping

**User Story:** As a user, I want flight prices to be automatically checked every day, so that I can track price changes without manual intervention.

#### Acceptance Criteria

1. THE Scheduler SHALL execute all configured Scraper modules once per day at a configurable time
2. WHEN the Scheduler triggers a scraping run, THE Scraper_Registry SHALL invoke each registered Scraper for every configured Route_Config
3. WHEN a Scraper successfully retrieves a price, THE Price_Store SHALL persist a Price_Record containing the price amount, currency, airline name, route details, and UTC timestamp
4. IF a Scraper fails to retrieve a price, THEN THE Scheduler SHALL log the failure with the airline name, route, and error description, and continue processing remaining routes
5. IF all Scrapers fail during a scheduled run, THEN THE Scheduler SHALL log a summary of all failures for that run

### Requirement 2: Airline-Specific Scraper Architecture

**User Story:** As a developer, I want each airline scraper to be an independent module, so that I can add support for new airlines without modifying existing code.

#### Acceptance Criteria

1. THE Scraper_Registry SHALL support registering new Scraper modules without modifying existing Scraper implementations
2. THE Scraper_Registry SHALL expose a consistent interface that each Scraper module implements: accepting a Route_Config and returning a Price_Record or an error
3. WHEN a new Scraper module is added to the registry, THE Scraper_Registry SHALL include the new Scraper in subsequent scheduled runs without code changes to the Scheduler
4. THE Scraper_Registry SHALL provide an Avianca Scraper module that extracts prices from the Avianca website
5. THE Scraper_Registry SHALL provide a Copa Airlines Scraper module that extracts prices from the Copa Airlines website

### Requirement 3: Configuration-Driven Route Management

**User Story:** As a user, I want to configure routes, dates, and airlines through a configuration file, so that I can easily change what flights are tracked without editing code.

#### Acceptance Criteria

1. THE Configuration_Manager SHALL load route parameters from a structured configuration file (JSON or YAML)
2. THE Configuration_Manager SHALL support multiple Route_Config entries in a single configuration file
3. WHEN a Route_Config is added to the configuration file, THE Configuration_Manager SHALL include the new route in the next scheduled scraping run
4. THE Configuration_Manager SHALL validate that each Route_Config contains a valid origin airport code, destination airport code, outbound date, and return date
5. IF a Route_Config contains invalid or missing fields, THEN THE Configuration_Manager SHALL report the specific validation error and skip the invalid route
6. THE Configuration_Manager SHALL support specifying which Scraper modules to use for each Route_Config

### Requirement 4: Environment Variable Management

**User Story:** As a developer, I want sensitive configuration and environment-specific settings stored in a .env file, so that I can easily move the project between devices and keep secrets out of version control.

#### Acceptance Criteria

1. THE Configuration_Manager SHALL load environment-specific settings from a .env file
2. THE Configuration_Manager SHALL use environment variables for sensitive values such as API keys, proxy settings, and notification endpoints
3. THE Configuration_Manager SHALL provide a .env.example template file documenting all required and optional environment variables
4. IF a required environment variable is missing, THEN THE Configuration_Manager SHALL exit with a descriptive error message identifying the missing variable

### Requirement 5: Historical Price Storage and Retrieval

**User Story:** As a user, I want all scraped prices stored over time, so that I can see how prices change and identify the best time to buy.

#### Acceptance Criteria

1. THE Price_Store SHALL persist all Price_Records in a structured, append-only format
2. THE Price_Store SHALL support querying Price_Records filtered by airline, origin, destination, and date range
3. THE Price_Store SHALL store data in a human-readable format (CSV or JSON Lines) for easy inspection and portability
4. WHEN a new Price_Record is stored, THE Price_Store SHALL not modify or overwrite previously stored Price_Records
5. THE Price_Store SHALL include a UTC timestamp for each Price_Record indicating when the price was captured

### Requirement 6: Price Trend Reporting

**User Story:** As a user, I want to see price trends for my tracked routes, so that I can decide when to purchase tickets.

#### Acceptance Criteria

1. WHEN requested, THE Trend_Reporter SHALL generate a summary showing the minimum, maximum, and current price for each tracked route
2. WHEN requested, THE Trend_Reporter SHALL display the price history for a specific route in chronological order
3. THE Trend_Reporter SHALL indicate the price direction (rising, falling, or stable) based on the last 7 days of Price_Records
4. IF fewer than 2 Price_Records exist for a route, THEN THE Trend_Reporter SHALL indicate that insufficient data is available for trend analysis

### Requirement 7: Project Setup and Portability

**User Story:** As a developer, I want the project to be easy to set up on any machine, so that I can clone the repo and get running quickly.

#### Acceptance Criteria

1. THE project SHALL include a dependency manifest file listing all required packages with pinned versions
2. THE project SHALL include a .gitignore file that excludes environment files, data files, and dependency directories from version control
3. THE project SHALL include a README file with setup instructions, usage examples, and architecture overview
4. THE project SHALL include a single setup command that installs all dependencies
5. WHEN a user clones the repository and runs the setup command, THE project SHALL be ready to execute after configuring the .env file

### Requirement 8: Logging and Observability

**User Story:** As a developer, I want clear logging of scraping activity, so that I can diagnose issues and verify the system is working correctly.

#### Acceptance Criteria

1. THE Scheduler SHALL log the start and end time of each scraping run
2. WHEN a Scraper retrieves a price, THE Scraper SHALL log the airline, route, and price amount at INFO level
3. IF a Scraper encounters an error, THEN THE Scraper SHALL log the error details including airline, route, and error type at ERROR level
4. THE Scheduler SHALL write logs to both the console and a rotating log file

### Requirement 9: Extensibility for Future Destinations and Airlines

**User Story:** As a developer, I want the system architecture to support adding new airlines and routes with minimal effort, so that the project can grow over time.

#### Acceptance Criteria

1. THE Scraper_Registry SHALL allow adding a new airline Scraper by implementing the Scraper interface and registering the module
2. THE Configuration_Manager SHALL accept new airport codes and date ranges without code changes
3. THE project SHALL include documentation describing how to add a new Scraper module
4. WHEN a new Scraper module is registered, THE Scraper_Registry SHALL validate that the module implements the required interface before accepting registration
