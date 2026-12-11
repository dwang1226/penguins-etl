"""Load stage: write the transformed tables to CSV files and a SQLite database."""

import sqlite3
from pathlib import Path

import pandas as pd

CLEAN_FILENAME = "penguins_clean.csv"
SUMMARY_FILENAME = "mass_by_species_island.csv"
REJECTED_FILENAME = "rejected_rows.csv"
CLEAN_TABLE = "penguins_clean"
SUMMARY_TABLE = "mass_by_species_island"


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


def load_to_database(clean: pd.DataFrame, summary: pd.DataFrame, db_path: str | Path) -> Path:
    """Save the clean rows and the summary as tables in a SQLite database file.

    Each run replaces both tables, so running the pipeline twice does not
    duplicate rows. The parent folder is created if needed.

    Returns:
        The path of the database file.
    """
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        clean.to_sql(CLEAN_TABLE, conn, if_exists="replace", index=False)
        summary.to_sql(SUMMARY_TABLE, conn, if_exists="replace", index=False)
    return path
