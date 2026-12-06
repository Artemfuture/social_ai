#!/bin/sh
set -eu
alembic upgrade head
if [ "${APP_ENV:-development}" != "production" ]; then
    python -m app.seed
fi
exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000
