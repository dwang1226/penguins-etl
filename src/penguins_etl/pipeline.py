"""Run the three ETL stages and record the results."""

import json
import logging
import os
import time
from pathlib import Path

from .extract import extract
from .load import load
from .transform import transform


def run_pipeline(input_path, output_dir, db_path=None):
    start = time.perf_counter()
    output_dir = Path(output_dir)
    if not db_path:
        db_path = output_dir / "penguins.db"

    raw = extract(input_path)
    logging.info("Extract: read %s records", len(raw))

    clean, summary, rejected, duplicates = transform(raw)
    logging.info("Transform: removed %s duplicates and rejected %s rows", duplicates, len(rejected))

    load(clean, summary, rejected, output_dir, db_path)
    logging.info("Load: saved CSVs in %s and SQLite tables in %s", output_dir, db_path)

    metrics = {
        "input_path": str(input_path),
        "output_dir": str(output_dir),
        "db_path": str(db_path),
        "records_read": len(raw),
        "duplicates_removed": duplicates,
        "records_rejected": len(rejected),
        "records_written": len(clean),
        "summary_rows": len(summary),
        "elapsed_seconds": round(time.perf_counter() - start, 4),
    }
    with open(output_dir / "metrics.json", "w") as file:
        json.dump(metrics, file, indent=2)
    logging.info("Wrote %s clean rows in %s seconds", len(clean), metrics["elapsed_seconds"])
    return metrics


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    input_path = os.getenv("INPUT_PATH", "data/penguins.csv")
    output_dir = os.getenv("OUTPUT_DIR", "output")
    run_pipeline(input_path, output_dir, os.getenv("DB_PATH"))


if __name__ == "__main__":
    main()
