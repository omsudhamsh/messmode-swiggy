#!/bin/sh
set -eu

# Apply schema migrations on every boot; Alembic is idempotent.
alembic upgrade head

# Optional first-deploy bootstrap: seeds the CMRCET Block A hostel, dish catalog,
# current-week menu, and demo cohort into an empty database. Without it a fresh
# production database has no campus mess or dishes to onboard with.
# `seed_database` skips when the demo campus already exists unless --reset is passed.
case "${SEED_DEMO_DATA:-false}" in
  true|TRUE|1|yes|YES)
    python -m app.seed
    ;;
esac

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
