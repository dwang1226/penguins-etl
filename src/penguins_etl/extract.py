"""Extract stage: read the raw penguins CSV file."""

from pathlib import Path

import pandas as pd

REQUIRED_COLUMNS = [
    "species",
    "island",
    "bill_length_mm",
    "bill_depth_mm",
    "flipper_length_mm",
    "body_mass_g",
    "sex",
    "year",
]


def extract(input_path: str | Path) -> pd.DataFrame:
    """Read the raw CSV and return every field as text.

    All values are kept as strings (no automatic type guessing) so that the
    transform stage owns every type conversion and missing-value decision.

    Raises:
        FileNotFoundError: if ``input_path`` does not exist.
        ValueError: if any column in ``REQUIRED_COLUMNS`` is absent.
    """
    path = Path(input_path)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")

    raw = pd.read_csv(path, dtype=str, keep_default_na=False)

    missing = [col for col in REQUIRED_COLUMNS if col not in raw.columns]
    if missing:
        raise ValueError(f"Input file {path} is missing required columns: {missing}")

    return raw[REQUIRED_COLUMNS]
