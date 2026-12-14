SHELL := /bin/bash
.PHONY: setup dev

PG_BIN ?= /opt/homebrew/opt/postgresql@17/bin
export PATH := $(PG_BIN):/opt/homebrew/bin:$(PATH)
export UV_PYTHON_DOWNLOADS := never

ROOT := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
PY := $(ROOT)/backend/.venv/bin/python

API_PORT ?= 8000
WEB_PORT ?= 5173
export API_PORT
export WEB_PORT

ifdef DB_NAME
override DATABASE_URL := postgresql+psycopg:///$(DB_NAME)
override TEST_DATABASE_URL := postgresql+psycopg:///$(DB_NAME)_test
export DATABASE_URL
export TEST_DATABASE_URL
endif

setup:
	@set -euo pipefail; \
	python3 "$(ROOT)/scripts/ensure_env.py"; \
	env_file="$(ROOT)/backend/.env"; \
	value_of() { \
	  local key="$$1"; \
	  local value="$${!key-}"; \
	  if [ -n "$$value" ]; then \
	    printf '%s' "$$value"; \
	    return; \
	  fi; \
	  awk -v k="$$key" 'index($$0, k "=")==1 {v=substr($$0, length(k)+2)} END {printf "%s", v}' "$$env_file"; \
	}; \
	name_of() { \
	  python3 -c 'import sys; from urllib.parse import urlparse; print(urlparse(sys.argv[1]).path.lstrip("/").split("/", 1)[0], end="")' "$$1"; \
	}; \
	db_url="$$(value_of DATABASE_URL)"; \
	test_url="$$(value_of TEST_DATABASE_URL)"; \
	db_name="$$(name_of "$$db_url")"; \
	test_name="$$(name_of "$$test_url")"; \
	if [ -z "$$db_name" ]; then echo "DATABASE_URL is missing a database name" >&2; exit 1; fi; \
	if [ -z "$$test_name" ]; then echo "TEST_DATABASE_URL is missing a database name" >&2; exit 1; fi; \
	case "$$test_name" in \
	  *_test) ;; \
	  *) echo "TEST_DATABASE_URL database $$test_name must end with _test" >&2; exit 1 ;; \
	esac; \
	for db in "$$db_name" "$$test_name"; do \
	  if ! psql -lqt | cut -d "|" -f 1 | grep -qw "$$db"; then createdb "$$db"; fi; \
	done; \
	(cd "$(ROOT)/backend" && uv sync); \
	(cd "$(ROOT)/frontend" && npm ci); \
	(cd "$(ROOT)/backend" && uv run alembic upgrade head); \
	(cd "$(ROOT)/backend" && uv run python -m app.seed)

dev:
	@set -euo pipefail; \
	"$(PY)" -c 'import os, sys; os.chdir(sys.argv[1]); os.setsid(); os.execvp(sys.argv[2], sys.argv[2:])' \
	  "$(ROOT)/backend" uv run uvicorn app.main:app --reload --port $(API_PORT) & \
	back_pid=$$!; \
	"$(PY)" -c 'import os, sys; os.chdir(sys.argv[1]); os.setsid(); os.execvp(sys.argv[2], sys.argv[2:])' \
	  "$(ROOT)/frontend" npm run dev & \
	front_pid=$$!; \
	cleanup() { \
	  kill -TERM -"$$back_pid" 2>/dev/null || true; \
	  kill -TERM -"$$front_pid" 2>/dev/null || true; \
	  wait "$$back_pid" "$$front_pid" 2>/dev/null || true; \
	}; \
	trap cleanup INT TERM; \
	while kill -0 "$$back_pid" 2>/dev/null && kill -0 "$$front_pid" 2>/dev/null; do \
	  sleep 1; \
	done; \
	cleanup
