.PHONY: install bootstrap run dry test lint clean

install:
	python3 -m venv .venv
	. .venv/bin/activate && pip install -U pip && pip install -e ".[dev]"

bootstrap:
	bash scripts/bootstrap_ffmpeg.sh

run:
	. .venv/bin/activate && content-factory run --niche "$(NICHE)"

dry:
	. .venv/bin/activate && DRY_RUN=true content-factory run --niche "$(NICHE)"

test:
	. .venv/bin/activate && pytest -q

lint:
	. .venv/bin/activate && ruff check src tests

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache build dist *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} +
