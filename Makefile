.PHONY: install test test-fast test-cov fuzz load clean

install:
	pip install -r requirements.txt
	pip install pytest pytest-cov pytest-xdist locust ruff

test:
	pytest tests/ -v

test-fast:
	pytest tests/ -x -q -n auto

test-cov:
	pytest tests/ --cov=. --cov-report=html

fuzz:
	python -m tests.fuzz.fuzz_protocol --iterations 10000

lint:
	ruff check .

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .coverage htmlcov coverage.xml
