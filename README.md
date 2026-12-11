# Palmer Penguins ETL Pipeline (Dockerized)

A containerized **Extract → Transform → Load** pipeline. It reads the Palmer Penguins
CSV, cleans it (types, missing values, duplicates, invalid rows), converts body mass to
kilograms, and saves the average body mass and flipper length of each species on each
island, as CSV files and in a SQLite database. One Docker command runs the whole pipeline.
The results land in a folder mounted from your machine, so they remain after the container
exits. A ready-made image is also published to the GitHub Container Registry.

## Architecture

![Architecture diagram](assets/architecture.svg)

*(Also available as [assets/architecture.png](assets/architecture.png).)*

| Stage | Module | Responsibility |
|---|---|---|
| Extract | `src/penguins_etl/extract.py` → `extract()` | Read the CSV with every field as text. Check that the 8 required columns exist, and raise a clear error if the file or a column is missing. |
| Transform | `src/penguins_etl/transform.py` → `transform()` | 1) `convert_types`: `"NA"`/blank values become null, measurements become float, `year` becomes integer. 2) `standardize_sex`: `male` / `female` / `unknown`. 3) `remove_duplicates`: remove repeated rows. 4) `split_invalid`: reject rows with no species or island, or a missing, non-numeric or non-positive `body_mass_g`, and record the reason. 5) `add_body_mass_kg`: `body_mass_g / 1000`. 6) `summarize_by_species_island`: count, average mass (kg) and average flipper length. |
| Load | `src/penguins_etl/load.py` → `load()`, `load_to_database()` | Write the clean rows, the summary and the rejected rows to CSV files in the output folder. Also load the clean rows and the summary into a SQLite database (`penguins.db`), replacing the tables on each run. |
| Orchestrator | `src/penguins_etl/pipeline.py` → `run_pipeline()` / `main()` | Run the three stages in order, log progress, and write run metrics (records read, duplicates, rejected, written, elapsed time) to `metrics.json`. |

## Data source

* **Dataset:** Palmer Archipelago (Antarctica) penguin data, 344 penguins observed from 2007 to 2009.
* **File used:** [`penguins.csv`](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv)
  from the [palmerpenguins](https://allisonhorst.github.io/palmerpenguins/) package. A fixed copy is
  committed at [`data/penguins.csv`](data/penguins.csv), so no download or account is needed.
* **Columns:** `species, island, bill_length_mm, bill_depth_mm, flipper_length_mm, body_mass_g, sex, year`.
  Missing values are written as `NA`. Two penguins have no measurements, and 11 have no recorded sex.

## Requirements

Only [Docker](https://docs.docker.com/get-docker/). Python and pandas are installed inside the
image, so nothing else needs to be installed on the host.

## Build

From the repository root:

```bash
docker build -t penguins-etl .
```

## Run the pipeline (one command)

macOS / Linux / Git Bash:

```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" penguins-etl
```

Windows PowerShell:

```powershell
docker run --rm -v "${PWD}/data:/app/data:ro" -v "${PWD}/output:/app/output" penguins-etl
```

* `./data` is mounted **read-only** at `/app/data`, and the pipeline reads `/app/data/penguins.csv`.
* `./output` is mounted at `/app/output`. Every result is written there and **stays on your machine**
  after the container exits.
* On Linux, you can add `--user "$(id -u):$(id -g)"` so the output files belong to your user instead of root.

Expected console output:

```text
INFO Extract: read 344 records from /app/data/penguins.csv
INFO Transform: removed 0 duplicates, rejected 2 invalid records, kept 342
INFO Load: wrote clean table to /app/output/penguins_clean.csv
INFO Load: wrote summary table to /app/output/mass_by_species_island.csv
INFO Load: wrote rejected table to /app/output/rejected_rows.csv
INFO Load: wrote clean and summary tables to SQLite database /app/output/penguins.db
INFO Metrics: {"input_path": "/app/data/penguins.csv", "records_read": 344, "duplicates_removed": 0, "records_rejected": 2, "records_written": 342, "summary_rows": 5, "elapsed_seconds": 0.018}
```

## Run the published image without building (GHCR)

The image is published to the GitHub Container Registry, so you can skip the build. It includes the
sample data, so this works from any folder:

```bash
docker run --rm -v "$(pwd)/output:/app/output" ghcr.io/<your-github-username>/<repo-name>:v1.0.0
```

Run the tests from the published image:

```bash
docker run --rm ghcr.io/<your-github-username>/<repo-name>:v1.0.0 pytest
```

The workflow in [`.github/workflows/publish-image.yml`](.github/workflows/publish-image.yml) builds the image,
runs the tests and checks the sample output on every push. When a version tag such as `v1.0.0` is pushed,
it also publishes `ghcr.io/<owner>/<repo>:v1.0.0` and `:latest`.

## Run the tests (inside the container)

```bash
docker run --rm penguins-etl pytest
```

pytest prints `PASSED`/`FAILED` for each test and exits with a **non-zero status if any test fails**.

## Configuration

No configuration is required: the defaults are set in the image. Two optional environment variables
are available (see [`.env.example`](.env.example)):

| Variable | Default in the image | Meaning |
|---|---|---|
| `INPUT_PATH` | `/app/data/penguins.csv` | CSV file to read |
| `OUTPUT_DIR` | `/app/output` | Folder the result files are written to |
| `DB_PATH` | `/app/output/penguins.db` | SQLite database file the clean and summary tables are loaded into |

SQLite is a file-based database, so it needs no server, username or password.

For example, to run the pipeline on a different file placed in `./data`:

```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" -e INPUT_PATH=/app/data/my_penguins.csv penguins-etl
```

## Output location and expected result

All files are written to **`./output/`** on the host (`/app/output` in the container).
Reference copies from the sample run are committed in [`expected_output/`](expected_output/).

| File | Contents |
|---|---|
| `mass_by_species_island.csv` | **Main result.** One row per species and island combination. |
| `penguins_clean.csv` | The 342 valid rows after cleaning, plus `body_mass_kg`. |
| `rejected_rows.csv` | Rows that were rejected, with a `rejection_reason` column. |
| `metrics.json` | Run metrics: records read, duplicates removed, rejected, written, summary rows and elapsed seconds. |
| `penguins.db` | SQLite database with the tables `penguins_clean` (342 rows) and `mass_by_species_island` (5 rows). |

Expected `output/mass_by_species_island.csv`:

| species | island | penguin_count | avg_body_mass_kg | avg_flipper_length_mm |
|---|---|---:|---:|---:|
| Adelie | Biscoe | 44 | 3.71 | 188.8 |
| Adelie | Dream | 56 | 3.69 | 189.7 |
| Adelie | Torgersen | 51 | 3.71 | 191.2 |
| Chinstrap | Dream | 68 | 3.73 | 195.8 |
| Gentoo | Biscoe | 123 | 5.08 | 217.2 |

To query the database without installing anything, use the Python inside the image:

```bash
docker run --rm -v "$(pwd)/output:/app/output" penguins-etl python -c "import sqlite3; [print(r) for r in sqlite3.connect('/app/output/penguins.db').execute('SELECT * FROM mass_by_species_island')]"
```

This prints the same five rows as the table above, e.g. `('Adelie', 'Biscoe', 44, 3.71, 188.8)`.

Expected `output/metrics.json` (`elapsed_seconds` changes from run to run):

```json
{
  "records_read": 344,
  "duplicates_removed": 0,
  "records_rejected": 2,
  "records_written": 342,
  "summary_rows": 5,
  "elapsed_seconds": 0.018
}
```

## Tests

All tests are in [`tests/test_pipeline.py`](tests/test_pipeline.py). Most use the hand-made 7-row fixture
[`tests/fixtures/penguins_small.csv`](tests/fixtures/penguins_small.csv), which contains one exact duplicate,
one row with every value `NA`, one row whose mass is `abc`, an upper-case `FEMALE` and a missing sex.

| Required case | Test(s) | Input → expected result |
|---|---|---|
| Extraction | `test_extract_small_csv_returns_7_records_with_required_fields` | 7-row file → 7 records, the 8 columns, first row's exact values |
| Transformation | `test_convert_types_parses_numbers`, `test_body_mass_converted_from_grams_to_kilograms`, `test_standardize_sex_lowercases_and_defaults_to_unknown`, `test_remove_duplicates_keeps_one_copy`, `test_summary_averages_by_species_and_island` | `"3750"` → 3750.0; 3750 g → 3.75 kg; `FEMALE` → `female`, `NA` → `unknown`; 2 identical rows → 1; 3.0 kg and 4.0 kg → average 3.5 |
| Invalid or missing data | `test_rows_with_missing_or_invalid_mass_are_rejected_with_reason`, `test_row_with_missing_species_is_rejected`, `test_missing_required_column_raises_clear_error`, `test_missing_input_file_raises_and_cli_exits_1` | mass `NA`/`abc`/`-5` → rejected with a reason; blank species → rejected; missing column → `ValueError`; missing file → `FileNotFoundError` and exit code 1 |
| Loading | `test_load_writes_files_with_expected_fields_and_values`, `test_load_to_database_writes_queryable_tables` | Saved CSVs have the expected columns, `body_mass_kg` values and `sex` values; the SQLite tables hold 4 clean rows and the 2 expected summary rows, and a second run does not duplicate them |
| Complete pipeline | `test_full_pipeline_on_small_sample_matches_expected_output`, `test_full_pipeline_on_real_sample_matches_committed_expected_output` | Small sample → [`expected_summary_small.csv`](tests/fixtures/expected_summary_small.csv) (in the CSV and in the database) and metrics 7/1/2/4; full sample → files in `expected_output/` |

## Project layout

```text
.
├── Dockerfile                  # image: python:3.12-slim + uv + locked dependencies
├── pyproject.toml / uv.lock    # dependencies (pandas; pytest for tests)
├── src/penguins_etl/
│   ├── extract.py              # Extract stage
│   ├── transform.py            # Transform stage
│   ├── load.py                 # Load stage (CSV files + SQLite)
│   └── pipeline.py             # orchestration, CLI, metrics
├── data/penguins.csv           # fixed sample input (344 rows)
├── expected_output/            # reference result of the sample run
├── output/                     # pipeline writes here (mounted from host)
├── tests/                      # pytest tests + small fixtures
├── assets/architecture.svg     # architecture diagram (+ .png)
├── .github/workflows/          # CI: build, test, publish image to GHCR
├── .env.example
└── LICENSE
```

## Extra credit implemented

* **Run metrics:** records read, duplicates removed, rejected and written, plus elapsed time, are logged and saved
  to `output/metrics.json`.
* **Database load:** the output is also loaded into a SQLite database (`output/penguins.db`). Its location comes
  from the `DB_PATH` environment variable, documented in `.env.example`.
* **GitHub Container Registry:** a versioned image (`v1.0.0`) is published by GitHub Actions and can be run
  without a build (see above).

## Running without Docker (optional, for development)

With [uv](https://docs.astral.sh/uv/) installed: `uv sync`, then `uv run penguins-etl` and `uv run pytest`.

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
* **Code:** written by YOUR NAME for Data Project 1 (Fall 2026), with help from Claude (Anthropic), an AI assistant.
  Released under the [MIT License](LICENSE).
