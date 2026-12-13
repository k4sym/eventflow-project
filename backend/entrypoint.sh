#!/bin/sh
# Container start: apply migrations, optionally load demo data, then serve with gunicorn.
set -e
python manage.py migrate --noinput
if [ "${SEED_DEMO:-0}" = "1" ]; then
  python manage.py seed_events --if-empty  # a restart never resets organizers' edits or sold seats
fi
exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8000 \
  --workers "${GUNICORN_WORKERS:-3}" \
  --access-logfile -
