"""Logging configuration for CheapTravelFinder.

Configures stdlib logging with both a console handler (StreamHandler) and a
rotating file handler (RotatingFileHandler).  The log level and log directory
are driven by :class:`~cheap_travel_finder.config.EnvConfig`.
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cheap_travel_finder.config import EnvConfig

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_LOG_DATE_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
_MAX_BYTES = 5 * 1024 * 1024  # 5 MB per log file
_BACKUP_COUNT = 3


def setup_logging(env: EnvConfig) -> None:
    """Configure the root logger with console and rotating file handlers.

    Creates the log directory if it does not already exist, then attaches:
    * A :class:`logging.StreamHandler` writing to *stderr* for console output.
    * A :class:`RotatingFileHandler` writing to ``<log_dir>/app.log`` with
      automatic rotation at 5 MB and up to 3 backup files.

    The log level is read from ``env.log_level`` and applied to the root
    logger so all child loggers inherit it.

    Args:
        env: The validated environment configuration.
    """
    log_dir = Path(env.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    level = getattr(logging, env.log_level.upper(), logging.INFO)
    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_LOG_DATE_FORMAT)

    # Console handler — writes to stderr
    console_handler = logging.StreamHandler(stream=sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)

    # Rotating file handler — writes to <log_dir>/app.log
    file_handler = RotatingFileHandler(
        filename=str(log_dir / "app.log"),
        maxBytes=_MAX_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Avoid duplicate handlers if setup_logging is called more than once.
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    logging.getLogger(__name__).info(
        "Logging configured: level=%s, log_dir=%s",
        env.log_level,
        log_dir,
    )
