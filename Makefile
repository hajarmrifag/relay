PYTHON ?= .venv/bin/python
DATA ?= .local/datasets/moroop-1.1.0/data
STORE ?= .local/engine
export MPLCONFIGDIR = .local/matplotlib

.PHONY: setup download audit figures docs reproduce test test-phase01 test-engine verify-reproducibility lint typecheck engine-ingest engine-investigate benchmark build
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock.txt -r requirements-engine.lock.txt
	$(PYTHON) -m pip install -e . --no-build-isolation --no-deps

download:
	$(PYTHON) scripts/download_data.py

audit:
	$(PYTHON) scripts/audit_data.py --data $(DATA)
	$(PYTHON) scripts/extended_checks.py --data $(DATA)

figures:
	$(PYTHON) scripts/plot_eda.py --data $(DATA)

docs:
	$(PYTHON) scripts/render_docs.py

reproduce:
	$(MAKE) audit
	$(MAKE) figures
	$(MAKE) docs

test: test-phase01 test-engine

test-phase01:
	$(PYTHON) -m pytest -q tests/test_data_contract.py --junitxml=.local/test-reports/phase01.xml

test-engine:
	$(PYTHON) -m pytest -q tests/engine --junitxml=.local/test-reports/engine.xml

verify-reproducibility:
	$(PYTHON) scripts/verify_reproducibility.py

lint:
	.venv/bin/ruff check src scripts tests
	.venv/bin/ruff format --check src scripts tests

typecheck:
	.venv/bin/mypy src/relay

engine-ingest:
	.venv/bin/relay ingest --store $(STORE)

engine-investigate:
	.venv/bin/relay investigations --store $(STORE) --cutoff 2026-08-01T00:10:00Z --variant cleaned --output reports/phase02/investigations.json

benchmark:
	.venv/bin/relay benchmark --store .local/benchmark-engine --runs 3 --warm-runs 7 --output reports/phase02/benchmark.json

build:
	$(PYTHON) -m build --wheel --no-isolation
