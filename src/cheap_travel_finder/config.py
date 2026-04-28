"""Configuration manager for CheapTravelFinder."""

from __future__ import annotations

import logging
import sys
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class EnvConfig(BaseSettings):
    """Environment variables loaded from .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    proxy_url: str | None = None
    log_level: str = "INFO"
    schedule_hour: int = 8
    schedule_minute: int = 0
    data_dir: str = "data"
    log_dir: str = "logs"

    # Email configuration (all optional)
    gmail_address: str | None = None
    gmail_app_password: str | None = None
    email_recipients: list[str] = []

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is a recognized Python logging level."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in valid_levels:
            msg = f"Invalid log level: {v}. Must be one of {', '.join(sorted(valid_levels))}"
            raise ValueError(msg)
        return upper

    @field_validator("schedule_hour")
    @classmethod
    def validate_schedule_hour(cls, v: int) -> int:
        """Validate schedule hour is 0-23."""
        if not 0 <= v <= 23:
            msg = f"schedule_hour must be between 0 and 23, got {v}"
            raise ValueError(msg)
        return v

    @field_validator("schedule_minute")
    @classmethod
    def validate_schedule_minute(cls, v: int) -> int:
        """Validate schedule minute is 0-59."""
        if not 0 <= v <= 59:
            msg = f"schedule_minute must be between 0 and 59, got {v}"
            raise ValueError(msg)
        return v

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
    airlines_filter: list[str] | None = None

    @field_validator("origin", "destination")
    @classmethod
    def validate_airport_code(cls, v: str) -> str:
        """Validate and normalize IATA airport codes to 3-letter uppercase."""
        if not v.isalpha() or len(v) != 3:
            msg = f"Invalid IATA code: {v!r}. Must be exactly 3 alphabetic characters."
            raise ValueError(msg)
        return v.upper()

    @field_validator("airlines")
    @classmethod
    def validate_airlines(cls, v: list[str]) -> list[str]:
        """Validate airline codes are non-empty and uppercase alpha."""
        if not v:
            msg = "Airlines list must not be empty."
            raise ValueError(msg)
        validated: list[str] = []
        for code in v:
            if not code.isalpha():
                msg = f"Invalid airline code: {code!r}. Must be alphabetic."
                raise ValueError(msg)
            validated.append(code.upper())
        return validated

    @model_validator(mode="after")
    def validate_date_order(self) -> RouteConfig:
        """Validate that outbound_date is before return_date."""
        if self.outbound_date >= self.return_date:
            msg = (
                f"outbound_date ({self.outbound_date}) must be before "
                f"return_date ({self.return_date})"
            )
            raise ValueError(msg)
        return self


class AppConfig(BaseModel):
    """Top-level configuration loaded from config.yaml."""

    routes: list[RouteConfig]


def load_config(config_path: str = "config.yaml") -> AppConfig:
    """Load and validate the YAML configuration file.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        A validated AppConfig instance.

    Raises:
        SystemExit: If the config file is not found or contains invalid YAML/data.
    """
    path = Path(config_path)
    if not path.exists():
        logger.error("Configuration file not found: %s", config_path)
        sys.exit(f"Error: Configuration file not found: {config_path}")

    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        logger.error("Failed to read configuration file: %s", e)
        sys.exit(f"Error: Failed to read configuration file: {e}")

    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as e:
        logger.error("Invalid YAML syntax in %s: %s", config_path, e)
        sys.exit(f"Error: Invalid YAML syntax in {config_path}: {e}")

    if data is None:
        logger.error("Configuration file is empty: %s", config_path)
        sys.exit(f"Error: Configuration file is empty: {config_path}")

    try:
        config = AppConfig.model_validate(data)
    except Exception as e:
        logger.error("Configuration validation error: %s", e)
        sys.exit(f"Error: Configuration validation error: {e}")

    logger.info("Loaded configuration with %d route(s) from %s", len(config.routes), config_path)
    return config


def load_env() -> EnvConfig:
    """Load and validate environment variables from .env file.

    Returns:
        A validated EnvConfig instance.

    Raises:
        SystemExit: If required environment variables are missing or invalid.
    """
    try:
        env = EnvConfig()
    except Exception as e:
        logger.error("Environment configuration error: %s", e)
        sys.exit(f"Error: Environment configuration error: {e}")

    logger.info("Loaded environment configuration (log_level=%s)", env.log_level)
    return env
