#!/bin/sh
# Every stage in order. Needs the PostgreSQL container described in the README.
set -e
uv run python scripts/prepare.py
uv run python scripts/load_db.py
uv run python scripts/evaluate.py
uv run python scripts/security_checks.py
uv run python scripts/revocation.py
uv run python scripts/answer.py
uv run python scripts/make_tables.py
