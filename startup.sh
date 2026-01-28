#!/usr/bin/env bash
set -euo pipefail

PYTHON_PACKAGES_DIR="/home/site/wwwroot/.python_packages/lib/site-packages"
mkdir -p "$PYTHON_PACKAGES_DIR"

if [ -f "/home/site/wwwroot/requirements.txt" ]; then
	python -m pip install --upgrade pip
	python -m pip install -r /home/site/wwwroot/requirements.txt --target "$PYTHON_PACKAGES_DIR"
fi

export PYTHONPATH="$PYTHON_PACKAGES_DIR:$PYTHONPATH"

exec gunicorn -k uvicorn.workers.UvicornWorker endurance_metrics.main:app --bind 0.0.0.0:${PORT:-8000}
