"""Shared paths for the test suite."""

from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).parent
PROJECT_DIR = TESTS_DIR.parent


@pytest.fixture
def fixtures_dir() -> Path:
    """Folder that holds the small, hand-written test inputs."""
    return TESTS_DIR / "fixtures"


@pytest.fixture
def small_csv(fixtures_dir: Path) -> Path:
    """7-row input: 1 exact duplicate, 1 row with all values NA, 1 row with mass 'abc'."""
    return fixtures_dir / "penguins_small.csv"
