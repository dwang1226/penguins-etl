"""Check each ETL stage and compare both sample runs with known results."""

import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from penguins_etl.extract import extract
from penguins_etl.transform import transform
from penguins_etl.load import load
from penguins_etl.pipeline import run_pipeline


def test_extract(small_csv):
    raw = extract(small_csv)
    assert raw.shape == (7, 8)
    assert raw.loc[0, "species"] == "Adelie"
    assert raw.loc[0, "body_mass_g"] == "3750"


def test_missing_column(fixtures_dir):
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(fixtures_dir / "missing_column.csv")


def test_conversion_and_duplicates(small_csv):
    clean, summary, rejected, duplicates = transform(extract(small_csv))
    assert duplicates == 1
    assert clean["body_mass_kg"].tolist() == [3.75, 3.85, 4.5, 5.7]
    assert clean["sex"].tolist() == ["male", "female", "unknown", "male"]
    assert summary.loc[0, "avg_body_mass_kg"] == 3.8


def test_invalid_mass(small_csv):
    clean, summary, rejected, duplicates = transform(extract(small_csv))
    # The sample contains one blank measurement and one mass of "abc".
    assert len(rejected) == 2
    assert rejected["body_mass_g"].isna().all()
    assert clean["body_mass_g"].min() > 0


def test_load_csv(small_csv, tmp_path):
    clean, summary, rejected, duplicates = transform(extract(small_csv))
    load(clean, summary, rejected, tmp_path, tmp_path / "penguins.db")
    saved = pd.read_csv(tmp_path / "penguins_clean.csv")
    assert saved.loc[0, "species"] == "Adelie"
    assert saved.loc[0, "body_mass_kg"] == 3.75
    errors = pd.read_csv(tmp_path / "rejected_rows.csv")
    assert len(errors) == 2
    assert errors["rejection_reason"].notna().all()


def test_database_rerun(small_csv, tmp_path):
    db = tmp_path / "custom.db"
    run_pipeline(small_csv, tmp_path, db)
    run_pipeline(small_csv, tmp_path, db)
    with sqlite3.connect(db) as connection:
        count = connection.execute("SELECT COUNT(*) FROM penguins_clean").fetchone()
        rows = connection.execute(
            "SELECT species, avg_body_mass_kg FROM mass_by_species_island ORDER BY species"
        ).fetchall()
    assert count[0] == 4
    assert rows == [("Adelie", 3.8), ("Gentoo", 5.1)]


def test_small_pipeline(small_csv, fixtures_dir, tmp_path):
    run_pipeline(small_csv, tmp_path)
    actual = pd.read_csv(tmp_path / "mass_by_species_island.csv")
    expected = pd.read_csv(fixtures_dir / "expected_summary_small.csv")
    pd.testing.assert_frame_equal(actual, expected)

    metrics = json.loads((tmp_path / "metrics.json").read_text())
    assert metrics["records_read"] == 7
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_rejected"] == 2
    assert metrics["records_written"] == 4
    assert metrics["elapsed_seconds"] >= 0


def test_full_sample(tmp_path):
    root = Path(__file__).resolve().parents[1]
    metrics = run_pipeline(root / "data" / "penguins.csv", tmp_path)
    assert metrics["records_read"] == 344
    assert metrics["records_rejected"] == 2
    assert metrics["records_written"] == 342
    assert (tmp_path / "penguins.db").exists()

    for name in ["mass_by_species_island.csv", "penguins_clean.csv"]:
        actual = pd.read_csv(tmp_path / name)
        expected = pd.read_csv(root / "expected_output" / name)
        pd.testing.assert_frame_equal(actual, expected)
