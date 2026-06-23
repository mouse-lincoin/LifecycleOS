.PHONY: install migrate api e2e demo

install:
	cd services/lifecycle-api && pip install -e ".[dev]"

migrate:
	cd services/lifecycle-api && alembic upgrade head

api:
	bash scripts/dev-api.sh

e2e:
	python tests/e2e/demo_workflow.py

demo: migrate api
