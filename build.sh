#!/usr/bin/env bash
set -o errexit

echo "==> Installing Python backend dependencies..."
pip install -r backend/requirements.txt

echo "==> Installing Node frontend dependencies & building React SPA..."
npm --prefix frontend install
npm --prefix frontend run build

echo "==> Running Django migrations..."
python backend/manage.py migrate --noinput

echo "==> Build complete!"
