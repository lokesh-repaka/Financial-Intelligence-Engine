# F20 — MLOps Best Practices (Experiment Tracking, Registry, Validation & Monitoring) 🚀

> **Priority:** P1
> **Status:** 📝 Planned
> **Depends on:** F5 (Isolation Forest), F5b (Autoencoder), F5c (LSTM)
> **Blocks:** None

---

## 1. 🎯 Feature Goal

To elevate the Financial Intelligence Engine from a prototype ML system to a production-grade MLOps platform. This feature implements end-to-end MLOps capabilities:

1. **Experiment Tracking & Model Registry:** Using MLflow to log hyperparameters, metrics, and models, and to manage model lifecycles (Staging → Production).
2. **Data Validation:** Using Great Expectations to prevent silent failures by ensuring incoming data matches expected training distributions.
3. **Automated Retraining Pipelines:** Using Airflow or GitHub Actions to automatically trigger retraining when data drift is detected or data volume reaches a threshold.
4. **Model Monitoring & Drift Detection:** Using Evidently AI to track concept drift and data drift in production.
5. **Data Versioning:** Using DVC to track the datasets used for training models, enabling full reproducibility.

---

## 2. 🧩 Backend Plan (Tools & Libraries)

### Step 1 — Data Versioning with DVC

**Goal:** Version control large CSV files (`sample_transactions.csv`, `new_txn.csv`) and training datasets.

*   **Setup:** Initialize DVC in the project root (`dvc init`).
*   **Action:** Add datasets to DVC (`dvc add <dataset>`). This generates a `.dvc` file that can be committed to Git.
*   **Remote Storage:** Configure DVC to push datasets to an S3 bucket or a local remote storage for shared team access.
*   **Workflow Integration:** Whenever `generate_synthetic_data.py` completes a major run, we capture the DB state, export a snapshot, and track it with DVC.

### Step 2 — Experiment Tracking & Model Registry with MLflow

**Goal:** Log runs, metrics (Precision, Recall, MAE, Contamination), and hyperparams (e.g., `n_estimators`, `contamination`).

*   **Files Modified:** `train_isolation_forest.py`, `train_autoencoder.py`, `train_lstm.py`
*   **Action:** Wrap the training code in `with mlflow.start_run():`.
*   **Tracking:**
    *   `mlflow.log_param("n_estimators", 200)`
    *   `mlflow.log_metric("anomaly_count", anomaly_count)`
    *   `mlflow.sklearn.log_model(model, "isolation_forest")` (or `mlflow.pytorch` for Deep Learning models).
*   **Registry:** Once trained, a model is registered in MLflow. The FastAPI backend will be updated to point to the `models:/FinanceAnomalyDetect_IsolationForest/Production` alias instead of a static `.joblib` file path in `config.py`.

### Step 3 — Data Validation with Great Expectations (GX)

**Goal:** Catch schema changes or distribution shifts *before* they break the model.

*   **Integration Point:** Inside `generate_synthetic_data.py` (before training) and API ingestion `api/v1/upload.py` (before inference).
*   **Action:** Create an Expectations Suite:
    *   `amount` must be >= 0.
    *   `z_score` distribution should roughly follow normal bounds.
    *   No unexpected missing values in `transaction_type`.
*   **Enforcement:** If validation fails, training is aborted, and an alert is sent.

### Step 4 — Model Monitoring & Drift Detection with Evidently AI

**Goal:** Monitor live inference data against the reference dataset (the data used for training).

*   **Action:** Create a scheduled Celery task (e.g., weekly) that generates an Evidently AI HTML dashboard.
*   **Metrics Tracked:**
    *   **Data Drift:** Did the distribution of `amount` or `tx_count_last_24h` change?
    *   **Target Drift:** Did the model suddenly start predicting 10% anomalies instead of 2%?
*   **Output:** The report is saved to `artifacts/reports/` and an alert is generated if drift surpasses a configured threshold.

### Step 5 — Automated Retraining Pipelines (Continuous Training)

**Goal:** Automate the retraining loops.

*   **Action:** Leverage Celery/Redis (or lightweight Airflow/GitHub Actions) to run a workflow:
    1. Extract new data from Postgres.
    2. Run Great Expectations (Validation).
    3. Run MLflow training script.
    4. Register accuracy. If accuracy > previous model, promote the new model to "Staging" in MLflow Registry.

---

## 3. 🔄 Integration Flow

```text
1. [Developer/Scheduler] -> Trigger Retraining Pipeline
        ↓
2. [Data Layer] -> Extract snapshot of transactions -> dvc add
        ↓
3. [Great Expectations] -> Validate data schema & distributions
        ↓ (If Pass)
4. [MLflow Run] -> train_isolation_forest.py & train_autoencoder.py
        ↓
    Logs: n_estimators, loss curves, thresholds -> MLflow Tracking Server
        ↓
    Saves: isolation_forest.joblib -> MLflow Model Registry (Tag: 'Staging')
        ↓
5. [Evaluation] -> If staging passes integration tests -> Promote to 'Production'
        ↓
6. [FastAPI Runtime] -> app.config pulls the latest 'Production' alias from MLflow
        ↓
7. [Evidently AI] -> Nightly Celery job compares live data vs training data for drift.
```

---

## 4. ⚠️ Common Mistakes to Avoid

1.  **Over-Engineering Too Early:** Don't set up a massive Kubernetes-based Airflow cluster. Use lightweight GitHub Actions or existing Celery workers for the retraining pipelines initially.
2.  **Ignoring the Config Updates:** If you move to MLflow Registry, you must update `config.py` in FastAPI to dynamically fetch the model, rather than relying strictly on the local `artifacts/` static file paths.
3.  **Logging Too Much Data in MLflow:** Log metrics and parameters, but avoid logging full datasets as artifacts in MLflow. Use DVC or S3 for datasets.
4.  **Silent GX Failures:** Ensure that Great Expectations validation actually *raises an exception* that halts the training pipeline if data is severely malformed.

---

## 5. ✅ Definition of Done

-   [ ] `dvc init` is run and `.dvc` files are tracking the synthetic datasets.
-   [ ] `train_isolation_forest.py`, `train_autoencoder.py`, and `train_lstm.py` push parameters, metrics, and models to MLflow.
-   [ ] A local MLflow Tracking Server is added to `docker-compose.yml`.
-   [ ] Great Expectations suite runs successfully before model training.
-   [ ] Evidently AI generates a preliminary "Data Drift" HTML report based on synthetic data chunks.
-   [ ] A Celery task (`worker.py`) is scheduled to trigger retraining and log it effectively.
