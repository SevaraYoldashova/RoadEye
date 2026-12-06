PY := .venv/bin/python
TEST_DATABASE_URL ?= postgres://roadeye:roadeye@localhost:5432/roadeye_test

.PHONY: venv run seed test lint-check clean
venv:
	python3 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r requirements-dev.txt

run:            ## start the API on $$PORT (default 8080); needs PostgreSQL
	$(PY) -m app

seed:           ## insert demo data (idempotent)
	$(PY) -m app.cli seed

test:           ## DB tests run when TEST_DATABASE_URL is reachable, otherwise they are skipped
	TEST_DATABASE_URL=$(TEST_DATABASE_URL) $(PY) -m pytest -q -rs

lint-check:
	$(PY) -m compileall -q app tests

clean:
	rm -rf .pytest_cache uploads && find . -name __pycache__ -not -path './.venv/*' -prune -exec rm -rf {} +
