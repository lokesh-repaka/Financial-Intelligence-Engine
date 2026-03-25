#!/bin/bash
cd "/Users/lokeshrepaka/Desktop/Finance anomoly detection/backend"
source .venv_new/bin/activate
echo "✅ Starting MLflow on http://localhost:5001"
mlflow server \
  --backend-store-uri sqlite:///mlflow.db \
  --default-artifact-root "./mlflow_artifacts" \
  --host 0.0.0.0 \
  --port 5001
