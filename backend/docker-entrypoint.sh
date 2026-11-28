#!/bin/sh
set -e

# Run migrations on the API container only (set RUN_MIGRATIONS=false on workers
# if you scale the API horizontally and prefer a dedicated migration job).
if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
  echo "Running database migrations..."
  alembic upgrade head
fi

exec "$@"
