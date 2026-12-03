# ============================================================
#  Bond Pricing Engine — Makefile
# ============================================================
.PHONY: install test test-unit test-integration test-invariants test-edge test-adversarial
.PHONY: benchmark api demo docker-build docker-run clean lint

PYTHON ?= python
PIP    ?= pip

install:
	$(PIP) install -e ".[test,dev]"

# ---- Testing ----
test:
	$(PYTHON) -m pytest tests/ -v --tb=short

test-unit:
	$(PYTHON) -m pytest tests/unit/ -v

test-integration:
	$(PYTHON) -m pytest tests/integration/ -v

test-invariants:
	$(PYTHON) -m pytest tests/invariants/ -v

test-edge:
	$(PYTHON) -m pytest tests/edge_cases/ -v

test-adversarial:
	$(PYTHON) -m pytest tests/adversarial/ -v

test-cov:
	$(PYTHON) -m pytest tests/ --cov=src --cov-report=term-missing

# ---- Run ----
demo:
	$(PYTHON) scripts/run_demo.py

benchmark:
	$(PYTHON) benchmarks/benchmark.py

api:
	$(PYTHON) -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

run: install demo

# ---- Docker ----
docker-build:
	docker build -t yubi-bond-pricer:latest .

docker-run:
	docker run --rm -p 8000:8000 yubi-bond-pricer:latest

# ---- Lint ----
lint:
	$(PYTHON) -m ruff check src/ tests/

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf dist/ build/ *.egg-info .pytest_cache/ .mypy_cache/
