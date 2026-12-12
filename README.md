# Palmer Penguins ETL

How do average body mass and flipper length vary by species and island? This pipeline reads a fixed [sample of 344 penguins](data/penguins.csv) from [Palmer Penguins](https://allisonhorst.github.io/palmerpenguins/) and produces a five-row summary.

## Architecture

![CSV input, Docker ETL stages and persistent host output](assets/architecture.svg)

The pipeline removes duplicates and rejects records missing a species, island or valid positive body mass. It converts grams to kilograms before averaging. Missing flipper lengths are excluded from the flipper average only. The cleaned data retains sex for reuse, with missing values recorded as `unknown`.

## Build and run

From the repository root with Docker installed (macOS or Linux), build the image and run the sample.

```sh
docker build -t penguins-etl .
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" penguins-etl
```

No setup is required beyond Docker. The three optional variables are documented in [.env.example](.env.example). `INPUT_PATH` defaults to `/app/data/penguins.csv`, `OUTPUT_DIR` to `/app/output`, and `DB_PATH` to `penguins.db` inside the output directory. Mount any custom output paths to keep results after the container exits.

## Automated tests

```sh
docker run --rm penguins-etl pytest
```

The [tests](tests/test_pipeline.py) cover extraction, transformations, invalid records, CSV and SQLite loading, and complete runs on both a seven-row fixture and the full sample.

## Expected output

The mounted [output directory](output/) retains the results. Of 344 records, two lack body mass and 342 remain. See [penguins_clean.csv](expected_output/penguins_clean.csv) for the valid rows and [rejected_rows.csv](expected_output/rejected_rows.csv) for rejection reasons.

The main result is [mass_by_species_island.csv](expected_output/mass_by_species_island.csv).

| species | island | penguin_count | avg_body_mass_kg | avg_flipper_length_mm |
|---|---|---:|---:|---:|
| Adelie | Biscoe | 44 | 3.71 | 188.8 |
| Adelie | Dream | 56 | 3.69 | 189.7 |
| Adelie | Torgersen | 51 | 3.71 | 191.2 |
| Chinstrap | Dream | 68 | 3.73 | 195.8 |
| Gentoo | Biscoe | 123 | 5.08 | 217.2 |

## Extra credit

- **Metrics** — `metrics.json` records rows read, duplicates, rejections, rows written, summary size, file paths and elapsed time.
- **Database** — `penguins.db` stores the clean and summary tables in SQLite. SQLite requires no credentials.
- **Published image** — Run the bundled sample without building locally.

```sh
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/dwang1226/penguins-etl:v1.0.1
```

## Credits and license

* **Data:** Gorman KB, Williams TD, Fraser WR (2014). *Ecological Sexual Dimorphism and Environmental
  Variability within a Community of Antarctic Penguins (Genus Pygoscelis).* PLoS ONE 9(3): e90081.
  [doi:10.1371/journal.pone.0090081](https://doi.org/10.1371/journal.pone.0090081). The data were collected by
  Dr. Kristen Gorman and the Palmer Station LTER, and are distributed in the
  [palmerpenguins](https://allisonhorst.github.io/palmerpenguins/) R package by Allison Horst, Alison Hill and
  Kristen Gorman under the CC0 license.
* **Libraries:** [pandas](https://pandas.pydata.org/) (BSD-3), [pytest](https://pytest.org/) (MIT),
  [SQLite](https://www.sqlite.org/) via Python's built-in `sqlite3` (public domain),
  [uv](https://github.com/astral-sh/uv) (MIT/Apache-2.0).
* **Code:** written by Diana Wang for Data Project 1 (Fall 2026), with help from Claude (Anthropic) and ChatGPT (OpenAI).
  Released under the [MIT License](LICENSE).
