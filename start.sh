cat > "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-mlflow.sh" << 'EOF'
#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting MLflow on http://localhost:5001"
mlflow server \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root "./mlflow_artifacts" \
  --host 0.0.0.0 \
  --port 5001
EOF

cat > "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-backend.sh" << 'EOF'
#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting Backend API on http://localhost:8000"
uvicorn app.main:app --reload
EOF

cat > "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-celery.sh" << 'EOF'
#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting Celery Worker (Python 3.12)"
celery -A app.worker.celery_app worker --loglevel=info --concurrency=1
EOF

cat > "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-frontend.sh" << 'EOF'
#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/frontend"
echo "✅ Starting Frontend on http://localhost:3000"
npm run dev
EOF

chmod +x "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-mlflow.sh"
chmod +x "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-backend.sh"
chmod +x "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-celery.sh"
chmod +x "/Users/lokeshrepaka/Desktop/Finance anomoly detection/start-frontend.sh"

echo "✅ All scripts updated to use .venv_new"

