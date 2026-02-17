.PHONY: test lint format typecheck install clean

install:
	pip install -e ".[dev]"

test:
	pytest -v

test-cov:
	pytest -v --cov=custom_components/skylight --cov-report=term-missing

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy custom_components/skylight

check: lint typecheck test

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name *.egg-info -exec rm -rf {} + 2>/dev/null || true
