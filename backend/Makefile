.PHONY: install dev test lint seed

install:
	python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt

dev:
	uvicorn app.main:app --reload --port 8000

test:
	pytest

lint:
	ruff check app tests

seed:
	python -m app.data.seed
