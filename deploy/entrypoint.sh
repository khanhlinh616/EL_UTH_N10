#!/bin/sh
set -e

alembic upgrade head
exec uvicorn app.main:app --app-dir be --host 0.0.0.0 --port 8000 --workers 1
