#!/bin/sh
set -eu

mkdir -p /app/data

attempts=0
until alembic upgrade head; do
    attempts=$((attempts + 1))
    if [ "$attempts" -ge 15 ]; then
        echo "Database migration failed after $attempts attempts." >&2
        exit 1
    fi
    echo "Waiting for database to become ready (attempt $attempts/15)..."
    sleep 2
done

exec fumchild
