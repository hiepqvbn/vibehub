PYTHON ?= python3.12
VENV_PYTHON := $(CURDIR)/.venv/bin/python

.PHONY: setup dev dev-demo migrate create-admin seed-demo test test-browser build

setup:
	$(PYTHON) -m venv .venv
	"$(VENV_PYTHON)" -m pip install -r backend/requirements-dev.txt
	npm --prefix frontend ci
	$(MAKE) migrate

dev:
	"$(VENV_PYTHON)" scripts/dev.py

dev-demo:
	VIBEHUB_PROFILE=demo "$(VENV_PYTHON)" scripts/dev.py

migrate:
	cd backend && "$(VENV_PYTHON)" -m app.cli migrate

create-admin:
	cd backend && "$(VENV_PYTHON)" -m app.cli create-admin

seed-demo:
	cd backend && VIBEHUB_PROFILE=demo "$(VENV_PYTHON)" -m app.cli seed-demo

test:
	cd backend && "$(VENV_PYTHON)" -m pytest -q

test-browser:
	"$(VENV_PYTHON)" scripts/test_browser.py

build:
	npm --prefix frontend run build
