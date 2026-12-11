# Palmer Penguins ETL pipeline image.
# Build: docker build -t penguins-etl .
FROM python:3.12-slim

# uv installs the exact dependency versions pinned in uv.lock
RUN pip install --no-cache-dir "uv==0.11.32"

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    INPUT_PATH=/app/data/penguins.csv \
    OUTPUT_DIR=/app/output \
    DB_PATH=/app/output/penguins.db

WORKDIR /app

# 1) Dependencies only, so this layer is cached when only the code changes
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project

# 2) Project code, tests, sample data and expected output (used by the tests)
COPY README.md ./
COPY src ./src
COPY tests ./tests
COPY data ./data
COPY expected_output ./expected_output
RUN uv sync --locked

# Default command: run the full pipeline (reads $INPUT_PATH, writes to $OUTPUT_DIR)
CMD ["penguins-etl"]
