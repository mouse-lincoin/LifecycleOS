.PHONY: install migrate api e2e e2e-sprint1 e2e-sprint2 e2e-sprint3 e2e-sprint4 e2e-sprint5 e2e-all seed seed-start-run pilot-check test demo

install:
	pip install -e packages/lifecycle-schemas
	cd services/lifecycle-api && pip install -e ".[dev]"

migrate:
	cd services/lifecycle-api && alembic upgrade head

api:
	bash scripts/dev-api.sh

e2e:
	python3 tests/e2e/demo_workflow.py

e2e-sprint1:
	python3 tests/e2e/sprint1_workflow.py

e2e-sprint2:
	python3 tests/e2e/sprint2_workflow.py

e2e-sprint3:
	python3 tests/e2e/sprint3_workflow.py

e2e-sprint4:
	python3 tests/e2e/sprint4_workflow.py

e2e-sprint5:
	python3 tests/e2e/sprint5_workflow.py

e2e-all: e2e-sprint1 e2e-sprint2 e2e-sprint3 e2e-sprint4 e2e-sprint5

seed:
	python3 scripts/seed_demo.py

seed-start-run:
	python3 scripts/seed_demo.py --start-run

pilot-check: migrate seed e2e-sprint5

test:
	python3 -m pytest tests/integration -q

demo: migrate api
