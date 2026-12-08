#!/usr/bin/env bash
# Render build script: install packages, collect static files, apply migrations.
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input
# Create/refresh the demo test accounts and sample friend requests (safe to repeat).
python manage.py seed_demo
