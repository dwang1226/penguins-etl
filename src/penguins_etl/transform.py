"""Clean measurements and summarize penguins by species and island."""

import pandas as pd


def transform(raw):
    df = raw.copy()
    for column in ["species", "island"]:
        df[column] = df[column].str.strip().replace("", pd.NA)

    for column in ["body_mass_g", "flipper_length_mm"]:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    # Keep sex consistent in the cleaned CSV when the source includes it.
    if "sex" in df:
        df["sex"] = df["sex"].str.strip().str.lower()
        df.loc[~df["sex"].isin(["male", "female"]), "sex"] = "unknown"

    df = df.drop_duplicates()
    duplicates = len(raw) - len(df)

    # Record why each unusable row was left out.
    df["rejection_reason"] = ""
    df.loc[df["body_mass_g"] <= 0, "rejection_reason"] = "non-positive body_mass_g"
    df.loc[df["body_mass_g"].isna(), "rejection_reason"] = "missing or non-numeric body_mass_g"
    df.loc[df["island"].isna(), "rejection_reason"] = "missing island"
    df.loc[df["species"].isna(), "rejection_reason"] = "missing species"

    rejected = df[df["rejection_reason"] != ""]
    clean = df[df["rejection_reason"] == ""].drop(columns="rejection_reason")
    clean["body_mass_kg"] = clean["body_mass_g"] / 1000

    summary = clean.groupby(["species", "island"], as_index=False).agg(
        penguin_count=("body_mass_kg", "size"),
        avg_body_mass_kg=("body_mass_kg", "mean"),
        avg_flipper_length_mm=("flipper_length_mm", "mean"),
    )
    summary = summary.round({"avg_body_mass_kg": 2, "avg_flipper_length_mm": 1})
    return clean, summary, rejected, duplicates
