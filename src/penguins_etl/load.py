"""Load stage: write the transformed tables to CSV files in the output directory."""

from pathlib import Path

import pandas as pd

CLEAN_FILENAME = "penguins_clean.csv"
SUMMARY_FILENAME = "mass_by_species_island.csv"
REJECTED_FILENAME = "rejected_rows.csv"


def load(
    clean: pd.DataFrame,
    summary: pd.DataFrame,
    rejected: pd.DataFrame,
    output_dir: str | Path,
) -> dict[str, Path]:
    """Write the clean rows, the summary and the rejected rows as CSV files.

    The output directory is created if it does not exist. In Docker it is a
    folder mounted from the host, so the files remain after the container exits.

    Returns:
        A mapping of table name to the path of the file written.
    """
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    paths = {
        "clean": out_dir / CLEAN_FILENAME,
        "summary": out_dir / SUMMARY_FILENAME,
        "rejected": out_dir / REJECTED_FILENAME,
    }
    clean.to_csv(paths["clean"], index=False)
    summary.to_csv(paths["summary"], index=False)
    rejected.to_csv(paths["rejected"], index=False)
    return paths
