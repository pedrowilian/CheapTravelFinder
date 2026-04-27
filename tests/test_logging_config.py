"""Tests for the logging configuration module."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from cheap_travel_finder.config import EnvConfig
from cheap_travel_finder.logging_config import setup_logging


class TestSetupLogging:
    """Tests for setup_logging()."""

    def test_creates_log_directory(self, tmp_path: object) -> None:
        """Log directory is auto-created when it does not exist."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "nested" / "logs"
        env = EnvConfig(log_level="DEBUG", log_dir=str(log_dir))
        setup_logging(env)
        assert log_dir.exists()
        assert log_dir.is_dir()

    def test_configures_console_handler(self, tmp_path: object) -> None:
        """Root logger gets a StreamHandler for console output."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "logs_console"
        env = EnvConfig(log_level="INFO", log_dir=str(log_dir))
        setup_logging(env)

        root = logging.getLogger()
        stream_handlers = [h for h in root.handlers if isinstance(h, logging.StreamHandler)
                           and not isinstance(h, RotatingFileHandler)]
        assert len(stream_handlers) == 1

    def test_configures_rotating_file_handler(self, tmp_path: object) -> None:
        """Root logger gets a RotatingFileHandler writing to app.log."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "logs_file"
        env = EnvConfig(log_level="WARNING", log_dir=str(log_dir))
        setup_logging(env)

        root = logging.getLogger()
        file_handlers = [h for h in root.handlers if isinstance(h, RotatingFileHandler)]
        assert len(file_handlers) == 1
        assert "app.log" in file_handlers[0].baseFilename

    def test_respects_configured_log_level(self, tmp_path: object) -> None:
        """Root logger level matches the EnvConfig log_level."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "logs_level"
        env = EnvConfig(log_level="ERROR", log_dir=str(log_dir))
        setup_logging(env)

        root = logging.getLogger()
        assert root.level == logging.ERROR

    def test_idempotent_no_duplicate_handlers(self, tmp_path: object) -> None:
        """Calling setup_logging twice does not duplicate handlers."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "logs_idem"
        env = EnvConfig(log_level="INFO", log_dir=str(log_dir))
        setup_logging(env)
        setup_logging(env)

        root = logging.getLogger()
        assert len(root.handlers) == 2  # 1 console + 1 file

    def test_log_file_is_writable(self, tmp_path: object) -> None:
        """A log message is actually written to the rotating log file."""
        from pathlib import Path

        log_dir = Path(str(tmp_path)) / "logs_write"
        env = EnvConfig(log_level="DEBUG", log_dir=str(log_dir))
        setup_logging(env)

        test_logger = logging.getLogger("test_write_check")
        test_logger.info("hello from test")

        log_file = log_dir / "app.log"
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "hello from test" in content
