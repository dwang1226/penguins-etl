"""Run the full ETL pipeline: extract -> transform -> load, and record run metrics."""

import argparse
import json
import logging
import os
import sys
import time
from pathlib import Path

from penguins_etl.extract import extract
from penguins_etl.load import load
from penguins_etl.transform import transform

DEFAULT_INPUT_PATH = "data/penguins.csv"
DEFAULT_OUTPUT_DIR = "output"
METRICS_FILENAME = "metrics.json"

logger = logging.getLogger("penguins_etl")


def run_pipeline(input_path: str | Path, output_dir: str | Path) -> dict:
    """Extract, transform and load one input file; return the run metrics.

    The metrics are also written to ``<output_dir>/metrics.json``.
    """
    start = time.perf_counter()

    raw = extract(input_path)
    logger.info("Extract: read %d records from %s", len(raw), input_path)

    result = transform(raw)
    logger.info(
        "Transform: removed %d duplicates, rejected %d invalid records, kept %d",
        result.duplicates_removed,
        len(result.rejected),
        len(result.clean),
    )

    paths = load(result.clean, result.summary, result.rejected, output_dir)
    for name, path in paths.items():
        logger.info("Load: wrote %s table to %s", name, path)

    metrics = {
        "input_path": str(input_path),
        "records_read": len(raw),
        "duplicates_removed": result.duplicates_removed,
        "records_rejected": len(result.rejected),
        "records_written": len(result.clean),
        "summary_rows": len(result.summary),
        "elapsed_seconds": round(time.perf_counter() - start, 4),
        "output_files": {name: str(path) for name, path in paths.items()},
    }
    metrics_path = Path(output_dir) / METRICS_FILENAME
    metrics_path.write_text(json.dumps(metrics, indent=2) + "\n")
    logger.info("Metrics: %s", json.dumps({k: v for k, v in metrics.items() if k != "output_files"}))
    return metrics


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Read input and output locations from the command line or environment variables."""
    parser = argparse.ArgumentParser(description="Palmer Penguins ETL pipeline")
    parser.add_argument(
        "--input",
        default=os.environ.get("INPUT_PATH", DEFAULT_INPUT_PATH),
        help="Path to the raw penguins CSV (env: INPUT_PATH)",
    )
    parser.add_argument(
        "--output-dir",
        default=os.environ.get("OUTPUT_DIR", DEFAULT_OUTPUT_DIR),
        help="Directory for the output files (env: OUTPUT_DIR)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point. Returns 0 on success and 1 on failure."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args(argv)
    try:
        run_pipeline(args.input, args.output_dir)
    except (FileNotFoundError, ValueError) as err:
        logger.error("Pipeline failed: %s", err)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
