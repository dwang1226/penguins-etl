"""Read the penguin sample and check the fields used in the summary."""

import pandas as pd


def extract(file_path):
    df = pd.read_csv(file_path, dtype=str, skipinitialspace=True)
    for column in ["species", "island", "body_mass_g", "flipper_length_mm"]:
        if column not in df.columns:
            raise ValueError(f"Missing required column: {column}")
    return df
