PYTHON ?= .venv/bin/python
DATA ?= .local/datasets/moroop-1.1.0/data
export MPLCONFIGDIR = .local/matplotlib

.PHONY: setup download audit figures docs reproduce test verify-reproducibility lint
setup:
	python3 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock.txt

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

test:
	$(PYTHON) -m pytest -q --junitxml=reports/tests.xml

verify-reproducibility:
	$(PYTHON) scripts/verify_reproducibility.py

lint:
	.venv/bin/ruff check scripts tests
	.venv/bin/ruff format --check scripts tests
