"""Smoke tests for CheapTravelFinder project structure.

Quick sanity checks that verify essential project files exist and
contain the expected content.
"""

from __future__ import annotations

from pathlib import Path

import pytest

# Project root is two levels up from this test file
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.smoke
class TestEnvExample:
    """Verify .env.example exists and documents all variables."""

    def test_env_example_exists(self) -> None:
        assert (PROJECT_ROOT / ".env.example").exists()

    def test_env_example_documents_proxy_url(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "PROXY_URL" in content

    def test_env_example_documents_log_level(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "LOG_LEVEL" in content

    def test_env_example_documents_schedule_hour(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "SCHEDULE_HOUR" in content

    def test_env_example_documents_schedule_minute(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "SCHEDULE_MINUTE" in content

    def test_env_example_documents_data_dir(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "DATA_DIR" in content

    def test_env_example_documents_log_dir(self) -> None:
        content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
        assert "LOG_DIR" in content


@pytest.mark.smoke
class TestRequirementsTxt:
    """Verify requirements.txt has pinned versions."""

    def test_requirements_txt_exists(self) -> None:
        assert (PROJECT_ROOT / "requirements.txt").exists()

    def test_requirements_txt_has_pinned_versions(self) -> None:
        content = (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8")
        non_empty_lines = [
            line.strip()
            for line in content.splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        assert len(non_empty_lines) > 0
        for line in non_empty_lines:
            assert "==" in line or ">=" in line, f"Dependency not pinned: {line}"


@pytest.mark.smoke
class TestGitignore:
    """Verify .gitignore excludes expected patterns."""

    def test_gitignore_exists(self) -> None:
        assert (PROJECT_ROOT / ".gitignore").exists()

    def test_gitignore_excludes_env(self) -> None:
        content = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
        assert ".env" in content

    def test_gitignore_excludes_data(self) -> None:
        content = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
        assert "data/" in content

    def test_gitignore_excludes_logs(self) -> None:
        content = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
        assert "logs/" in content


def _read_readme() -> str:
    """Read README.md with encoding fallback for BOM/UTF-16 files."""
    readme_path = PROJECT_ROOT / "README.md"
    for encoding in ("utf-8-sig", "utf-8", "utf-16"):
        try:
            return readme_path.read_text(encoding=encoding)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return readme_path.read_text(encoding="utf-8", errors="replace")


@pytest.mark.smoke
class TestReadme:
    """Verify README.md contains required sections."""

    def test_readme_exists(self) -> None:
        assert (PROJECT_ROOT / "README.md").exists()

    def test_readme_contains_setup_section(self) -> None:
        content = _read_readme()
        assert "Setup" in content

    def test_readme_contains_usage_section(self) -> None:
        content = _read_readme()
        assert "Usage" in content

    def test_readme_contains_architecture_section(self) -> None:
        content = _read_readme()
        assert "Architecture" in content

    def test_readme_contains_adding_a_scraper_section(self) -> None:
        content = _read_readme()
        assert "Adding a" in content and "Scraper" in content
