#!/bin/sh
set -eu

cd /app/backend
export FLASK_APP=wsgi:app

flask db upgrade
exec gunicorn -w 1 --threads 100 -b "0.0.0.0:${PORT:-10000}" wsgi:app
