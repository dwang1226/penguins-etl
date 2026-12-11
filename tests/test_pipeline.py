"""Automated tests for the Palmer Penguins ETL pipeline.

The small fixture tests/fixtures/penguins_small.csv has 7 data rows:
  1. Adelie/Torgersen 3750 g male
  2. Adelie/Torgersen 3850 g FEMALE      (upper case -> "female")
  3. exact copy of row 2                 (duplicate -> removed)
  4. Gentoo/Biscoe   4500 g sex "NA"     (sex -> "unknown", row kept)
  5. Gentoo/Biscoe   5700 g male
  6. Adelie/Torgersen, every measurement "NA"  (rejected: missing mass)
  7. Chinstrap/Dream, body_mass_g "abc"        (rejected: non-numeric mass)
So: 7 read, 1 duplicate removed, 2 rejected, 4 written, 2 summary rows.
"""

import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from penguins_etl.extract import REQUIRED_COLUMNS, extract
from penguins_etl.load import CLEAN_FILENAME, CLEAN_TABLE, SUMMARY_FILENAME, SUMMARY_TABLE, load, load_to_database
from penguins_etl.pipeline import main, run_pipeline
from penguins_etl.transform import (
    add_body_mass_kg,
    convert_types,
    remove_duplicates,
    split_invalid,
    standardize_sex,
    summarize_by_species_island,
    transform,
)

from .conftest import PROJECT_DIR


def raw_frame(rows: list[dict]) -> pd.DataFrame:
    """Build a raw (all-text) frame like extract() returns, filling unspecified fields."""
    defaults = {
        "species": "Adelie",
        "island": "Dream",
        "bill_length_mm": "40.0",
        "bill_depth_mm": "18.0",
        "flipper_length_mm": "190",
        "body_mass_g": "3700",
        "sex": "male",
        "year": "2008",
    }
    return pd.DataFrame([{**defaults, **row} for row in rows], columns=REQUIRED_COLUMNS, dtype=str)


# --- 1. Extraction ---------------------------------------------------------


def test_extract_small_csv_returns_7_records_with_required_fields(small_csv):
    """Known 7-row file -> 7 records, the 8 required columns, values kept as text."""
    raw = extract(small_csv)

    assert len(raw) == 7
    assert list(raw.columns) == REQUIRED_COLUMNS
    assert raw.loc[0].to_dict() == {
        "species": "Adelie",
        "island": "Torgersen",
        "bill_length_mm": "39.1",
        "bill_depth_mm": "18.7",
        "flipper_length_mm": "181",
        "body_mass_g": "3750",
        "sex": "male",
        "year": "2007",
    }
    assert raw.loc[6, "body_mass_g"] == "abc"


# --- 2. Transformations ----------------------------------------------------


def test_convert_types_parses_numbers():
    """'3750' -> 3750.0, '39.1' -> 39.1, '2007' -> 2007 (integer)."""
    typed = convert_types(raw_frame([{"body_mass_g": "3750", "bill_length_mm": "39.1", "year": "2007"}]))

    assert typed.loc[0, "body_mass_g"] == 3750.0
    assert typed.loc[0, "bill_length_mm"] == pytest.approx(39.1)
    assert typed.loc[0, "year"] == 2007
    assert pd.api.types.is_float_dtype(typed["body_mass_g"])


def test_body_mass_converted_from_grams_to_kilograms():
    """3750 g -> 3.75 kg and 5700 g -> 5.7 kg."""
    typed = convert_types(raw_frame([{"body_mass_g": "3750"}, {"body_mass_g": "5700"}]))
    with_kg = add_body_mass_kg(typed)

    assert with_kg["body_mass_kg"].tolist() == [3.75, 5.7]


def test_standardize_sex_lowercases_and_defaults_to_unknown():
    """'FEMALE' -> 'female', 'Male' -> 'male', 'NA' -> 'unknown', 'x' -> 'unknown'."""
    typed = convert_types(raw_frame([{"sex": "FEMALE"}, {"sex": "Male"}, {"sex": "NA"}, {"sex": "x"}]))

    assert standardize_sex(typed)["sex"].tolist() == ["female", "male", "unknown", "unknown"]


def test_remove_duplicates_keeps_one_copy():
    """Two identical rows plus one different row -> 2 rows kept, 1 removed."""
    typed = convert_types(raw_frame([{"body_mass_g": "3800"}, {"body_mass_g": "3800"}, {"body_mass_g": "4000"}]))
    deduped, removed = remove_duplicates(typed)

    assert removed == 1
    assert deduped["body_mass_g"].tolist() == [3800.0, 4000.0]


def test_summary_averages_by_species_and_island():
    """Adelie/Dream 3.0 kg & 4.0 kg -> count 2, avg 3.5; Gentoo/Biscoe 5.0 kg -> count 1, avg 5.0."""
    rows = [
        {"species": "Adelie", "island": "Dream", "body_mass_g": "3000", "flipper_length_mm": "180"},
        {"species": "Adelie", "island": "Dream", "body_mass_g": "4000", "flipper_length_mm": "191"},
        {"species": "Gentoo", "island": "Biscoe", "body_mass_g": "5000", "flipper_length_mm": "220"},
    ]
    summary = summarize_by_species_island(add_body_mass_kg(convert_types(raw_frame(rows))))

    assert summary.to_dict("records") == [
        {"species": "Adelie", "island": "Dream", "penguin_count": 2,
         "avg_body_mass_kg": 3.5, "avg_flipper_length_mm": 185.5},
        {"species": "Gentoo", "island": "Biscoe", "penguin_count": 1,
         "avg_body_mass_kg": 5.0, "avg_flipper_length_mm": 220.0},
    ]


# --- 3. Invalid or missing data -------------------------------------------


def test_rows_with_missing_or_invalid_mass_are_rejected_with_reason():
    """Mass 'NA', 'abc' and '-5' are rejected with a reason; the valid row is kept."""
    typed = convert_types(
        raw_frame([{"body_mass_g": "3700"}, {"body_mass_g": "NA"}, {"body_mass_g": "abc"}, {"body_mass_g": "-5"}])
    )
    valid, rejected = split_invalid(typed)

    assert valid["body_mass_g"].tolist() == [3700.0]
    assert rejected["rejection_reason"].tolist() == [
        "missing or non-numeric body_mass_g",
        "missing or non-numeric body_mass_g",
        "body_mass_g not positive",
    ]


def test_row_with_missing_species_is_rejected():
    """A blank species -> rejected with reason 'missing species'."""
    valid, rejected = split_invalid(convert_types(raw_frame([{"species": ""}])))

    assert valid.empty
    assert rejected.loc[0, "rejection_reason"] == "missing species"


def test_missing_required_column_raises_clear_error(fixtures_dir):
    """A file without body_mass_g -> ValueError naming the missing column."""
    with pytest.raises(ValueError, match="body_mass_g"):
        extract(fixtures_dir / "missing_column.csv")


def test_missing_input_file_raises_and_cli_exits_1(tmp_path):
    """A path that does not exist -> FileNotFoundError, and the CLI returns exit code 1."""
    missing = tmp_path / "nope.csv"
    with pytest.raises(FileNotFoundError):
        extract(missing)
    assert main(["--input", str(missing), "--output-dir", str(tmp_path / "out")]) == 1


# --- 4. Loading -----------------------------------------------------------


def test_load_writes_files_with_expected_fields_and_values(small_csv, tmp_path):
    """Loading the small sample writes CSVs whose columns and values match the transformed data."""
    result = transform(extract(small_csv))
    paths = load(result.clean, result.summary, result.rejected, tmp_path)

    assert paths["clean"] == tmp_path / CLEAN_FILENAME
    assert paths["summary"] == tmp_path / SUMMARY_FILENAME
    for path in paths.values():
        assert path.is_file()

    saved_clean = pd.read_csv(paths["clean"])
    assert list(saved_clean.columns) == REQUIRED_COLUMNS + ["body_mass_kg"]
    assert saved_clean["body_mass_kg"].tolist() == [3.75, 3.85, 4.5, 5.7]
    assert saved_clean["sex"].tolist() == ["male", "female", "unknown", "male"]

    saved_rejected = pd.read_csv(paths["rejected"])
    assert saved_rejected["species"].tolist() == ["Adelie", "Chinstrap"]


def test_load_to_database_writes_queryable_tables(small_csv, tmp_path):
    """Small sample -> SQLite tables with 4 clean rows and the 2 summary rows; a 2nd run does not duplicate."""
    result = transform(extract(small_csv))
    db_path = tmp_path / "test.db"
    load_to_database(result.clean, result.summary, db_path)
    load_to_database(result.clean, result.summary, db_path)  # re-run replaces, never appends

    with sqlite3.connect(db_path) as conn:
        clean_count = conn.execute(f"SELECT COUNT(*) FROM {CLEAN_TABLE}").fetchone()[0]
        summary_rows = conn.execute(
            f"SELECT species, island, penguin_count, avg_body_mass_kg FROM {SUMMARY_TABLE} ORDER BY species"
        ).fetchall()

    assert clean_count == 4
    assert summary_rows == [("Adelie", "Torgersen", 2, 3.8), ("Gentoo", "Biscoe", 2, 5.1)]


# --- 5. Complete pipeline -------------------------------------------------


def test_full_pipeline_on_small_sample_matches_expected_output(small_csv, fixtures_dir, tmp_path):
    """7-row sample -> the 2-row expected summary, and metrics 7 read / 1 dup / 2 rejected / 4 written."""
    metrics = run_pipeline(small_csv, tmp_path)

    actual = pd.read_csv(tmp_path / SUMMARY_FILENAME)
    expected = pd.read_csv(fixtures_dir / "expected_summary_small.csv")
    pd.testing.assert_frame_equal(actual, expected)

    assert metrics["records_read"] == 7
    assert metrics["duplicates_removed"] == 1
    assert metrics["records_rejected"] == 2
    assert metrics["records_written"] == 4
    assert metrics["summary_rows"] == 2
    saved_metrics = json.loads((tmp_path / "metrics.json").read_text())
    assert saved_metrics["records_written"] == 4
    with sqlite3.connect(tmp_path / "penguins.db") as conn:
        db_summary = pd.read_sql(f"SELECT * FROM {SUMMARY_TABLE}", conn)
    pd.testing.assert_frame_equal(db_summary, expected)


def test_full_pipeline_on_real_sample_matches_committed_expected_output(tmp_path):
    """data/penguins.csv (344 rows) -> the committed expected_output/ files, with 2 rows rejected."""
    metrics = run_pipeline(PROJECT_DIR / "data" / "penguins.csv", tmp_path)

    assert metrics["records_read"] == 344
    assert metrics["records_rejected"] == 2
    assert metrics["records_written"] == 342
    for name in (SUMMARY_FILENAME, CLEAN_FILENAME):
        actual = pd.read_csv(tmp_path / name)
        expected = pd.read_csv(PROJECT_DIR / "expected_output" / name)
        pd.testing.assert_frame_equal(actual, expected)
