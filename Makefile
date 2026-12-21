PYTHON ?= python3.12
VENV_PYTHON := $(CURDIR)/.venv/bin/python
VIBEHUB_TEST_IMAGE ?= inventory-vibehub-test:local
VIBEHUB_TEST_RELAY_IMAGE ?= python:3.12-alpine

.PHONY: setup setup-runtime dev dev-demo migrate create-admin create-user reset-password seed-demo test test-browser test-runtime build runtime-agent runtime-status

setup:
	$(PYTHON) -m venv .venv
	"$(VENV_PYTHON)" -m pip install -r backend/requirements-dev.txt
	npm --prefix frontend ci
	$(MAKE) migrate

setup-runtime:
	"$(VENV_PYTHON)" -m pip install -r backend/requirements-runtime.txt

runtime-agent:
	cd backend && "$(VENV_PYTHON)" -m runtime_agent serve

runtime-status:
	cd backend && "$(VENV_PYTHON)" -m runtime_agent status

dev:
	"$(VENV_PYTHON)" scripts/dev.py

dev-demo:
	VIBEHUB_PROFILE=demo "$(VENV_PYTHON)" scripts/dev.py

migrate:
	cd backend && "$(VENV_PYTHON)" -m app.cli migrate

create-admin:
	cd backend && "$(VENV_PYTHON)" -m app.cli create-admin

create-user:
	cd backend && "$(VENV_PYTHON)" -m app.cli create-user

reset-password:
	cd backend && "$(VENV_PYTHON)" -m app.cli reset-password

seed-demo:
	cd backend && VIBEHUB_PROFILE=demo "$(VENV_PYTHON)" -m app.cli seed-demo

test:
	cd backend && "$(VENV_PYTHON)" -m pytest -q

test-browser:
	"$(VENV_PYTHON)" scripts/test_browser.py

test-runtime:
	cd backend && VIBEHUB_TEST_IMAGE="$(VIBEHUB_TEST_IMAGE)" VIBEHUB_TEST_RELAY_IMAGE="$(VIBEHUB_TEST_RELAY_IMAGE)" \
		"$(VENV_PYTHON)" -m pytest -q tests/test_runtime_docker.py tests/test_release_docker.py

build:
	npm --prefix frontend run build
