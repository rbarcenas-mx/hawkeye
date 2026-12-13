.PHONY: test run migrate

install:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

migrate:
	.venv/bin/alembic upgrade head

test:
	.venv/bin/pytest tests/ -v

run:
	.venv/bin/python -m hawkeye.run_once

dashboard:
	.venv/bin/python -m uvicorn hawkeye.api.app:create_app --factory --host 127.0.0.1 --port 8000
