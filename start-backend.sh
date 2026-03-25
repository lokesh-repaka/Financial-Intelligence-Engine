#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting Backend API on http://localhost:8000"
uvicorn app.main:app --reload
