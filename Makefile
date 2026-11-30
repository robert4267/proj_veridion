# On Windows without make, run the commands on the right directly.
.PHONY: install test lint env summary all

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest -q

lint:
	python -m ruff check src scripts tests

env:
	python scripts/env_check.py

# Offline: recomputes every README number from data/ into results/summary.json.
summary:
	python -m vatfind.run_all

all: lint test summary
