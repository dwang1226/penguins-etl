"""Save the results in the mounted output folder and SQLite."""

import sqlite3
from pathlib import Path


def load(clean, summary, rejected, output_dir, db_path):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    clean.to_csv(output_dir / "penguins_clean.csv", index=False)
    summary.to_csv(output_dir / "mass_by_species_island.csv", index=False)
    rejected.to_csv(output_dir / "rejected_rows.csv", index=False)

    # Replace both tables so rerunning the pipeline does not duplicate rows.
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    try:
        clean.to_sql("penguins_clean", connection, if_exists="replace", index=False)
        summary.to_sql("mass_by_species_island", connection, if_exists="replace", index=False)
    finally:
        connection.close()
