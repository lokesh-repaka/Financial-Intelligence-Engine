#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting Celery Worker (Python 3.12)"
celery -A app.worker.celery_app worker --loglevel=info --concurrency=1
