"""Transform stage: clean the raw records and build the summary table."""

from dataclasses import dataclass

import pandas as pd

MEASUREMENT_COLUMNS = ["bill_length_mm", "bill_depth_mm", "flipper_length_mm", "body_mass_g"]
TEXT_COLUMNS = ["species", "island", "sex"]
MISSING_TOKENS = ["", "NA", "N/A", "na", "n/a", "null", "NULL", "None", "."]
VALID_SEX_VALUES = {"male", "female"}
UNKNOWN_SEX = "unknown"


@dataclass
class TransformResult:
    """Everything the transform stage produces."""

    clean: pd.DataFrame  # one row per valid penguin, with body_mass_kg
    summary: pd.DataFrame  # averages by species and island
    rejected: pd.DataFrame  # invalid rows plus a rejection_reason column
    duplicates_removed: int


def convert_types(raw: pd.DataFrame) -> pd.DataFrame:
    """Trim text, turn missing-value tokens into NA and cast numeric columns.

    Measurements become float64 and ``year`` becomes a nullable integer.

    A value that cannot be parsed as a number (for example ``"abc"``)
    becomes NA, so the validation step can reject it.
    """
    df = raw.copy()
    for col in df.columns:
        df[col] = df[col].str.strip().replace(MISSING_TOKENS, pd.NA)
    for col in MEASUREMENT_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce").astype("float64")
    df["year"] = pd.to_numeric(df["year"], errors="coerce").astype("Int64")
    return df


def standardize_sex(df: pd.DataFrame) -> pd.DataFrame:
    """Lower-case ``sex`` and replace missing or unexpected values with ``"unknown"``."""
    out = df.copy()
    sex = out["sex"].str.lower()
    out["sex"] = sex.where(sex.isin(VALID_SEX_VALUES), UNKNOWN_SEX)
    return out


def remove_duplicates(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Drop rows that repeat an earlier row exactly; return the rows and the count removed."""
    deduped = df.drop_duplicates(keep="first").reset_index(drop=True)
    return deduped, len(df) - len(deduped)


def split_invalid(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate valid rows from rows that cannot be used in the summary.

    A row is rejected when species or island is missing, or when body_mass_g
    is missing, non-numeric or not positive. Rejected rows get a
    ``rejection_reason`` column that explains why.
    """
    reasons = pd.Series("", index=df.index, dtype="object")
    reasons[df["species"].isna()] += "missing species; "
    reasons[df["island"].isna()] += "missing island; "
    reasons[df["body_mass_g"].isna()] += "missing or non-numeric body_mass_g; "
    reasons[df["body_mass_g"].notna() & (df["body_mass_g"] <= 0)] += "body_mass_g not positive; "

    is_invalid = reasons != ""
    valid = df[~is_invalid].reset_index(drop=True)
    rejected = df[is_invalid].copy()
    rejected["rejection_reason"] = reasons[is_invalid].str.rstrip("; ")
    return valid, rejected.reset_index(drop=True)


def add_body_mass_kg(df: pd.DataFrame) -> pd.DataFrame:
    """Add ``body_mass_kg`` = body_mass_g / 1000, rounded to 3 decimals."""
    out = df.copy()
    out["body_mass_kg"] = (out["body_mass_g"] / 1000).round(3)
    return out


def summarize_by_species_island(df: pd.DataFrame) -> pd.DataFrame:
    """Count penguins and average body mass (kg) and flipper length per species and island."""
    summary = (
        df.groupby(["species", "island"], as_index=False)
        .agg(
            penguin_count=("body_mass_kg", "size"),
            avg_body_mass_kg=("body_mass_kg", "mean"),
            avg_flipper_length_mm=("flipper_length_mm", "mean"),
        )
        .sort_values(["species", "island"])
        .reset_index(drop=True)
    )
    summary["avg_body_mass_kg"] = summary["avg_body_mass_kg"].round(2)
    summary["avg_flipper_length_mm"] = summary["avg_flipper_length_mm"].round(1)
    return summary


def transform(raw: pd.DataFrame) -> TransformResult:
    """Run every cleaning step in order, then summarize the valid rows."""
    typed = convert_types(raw)
    standardized = standardize_sex(typed)
    deduped, duplicates_removed = remove_duplicates(standardized)
    valid, rejected = split_invalid(deduped)
    clean = add_body_mass_kg(valid)
    summary = summarize_by_species_island(clean)
    return TransformResult(
        clean=clean,
        summary=summary,
        rejected=rejected,
        duplicates_removed=duplicates_removed,
    )
