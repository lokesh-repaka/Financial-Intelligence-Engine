# F5 — ML Engine: Isolation Forest (Unsupervised Anomaly Detection) ✅

> **Priority:** P1
> **Status:** ✅ Done
> **Depends on:** F12, F19 (ITool interface), F2 (features computed)
> **Blocks:** F6 (hybrid scoring needs ml_score)

---

## 1. 🎯 Feature Goal

Train an Isolation Forest model on historical transaction features and wrap it as an
`ITool` so the Investigator Agent can call it exactly like the rule or stat engines.

**Input:** Feature vector for one transaction (8 numerical features)
**Output:** `ToolResult` with anomaly score and prediction (`-1` = anomaly, `1` = normal)

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — Define Feature Vector

The model uses these 8 features (must be consistent between training and inference):
```python
FEATURE_COLUMNS = [
    "amount",
    "z_score",
    "deviation_ratio",
    "amount_vs_user_avg",
    "txn_count_last_24h",
    "freq_ratio",
    "day_of_week",
    "is_weekend",   # encode as 0/1
]
```

Document this list clearly — if you add/remove columns, you must retrain.

---

### Step 2 — Offline Training Script (`ml_training/train_isolation_forest.py`)

This script runs **once**, outside the API. It is NOT part of the web server.

Steps inside the script:
1. Connect to PostgreSQL directly using `psycopg2` (sync — this is a script, not FastAPI)
2. Load all rows from `features` table for the tenant into a DataFrame
3. Select only `FEATURE_COLUMNS` — drop all others
4. Handle NaN values:
   - `fillna(0)` for frequency-based features
   - `fillna(df[col].median())` for ratio-based features
5. Train the model:
   ```python
   from sklearn.ensemble import IsolationForest
   model = IsolationForest(
       n_estimators=200,
       contamination=0.05,   # expect ~5% anomalies
       random_state=42,
       n_jobs=-1             # use all CPU cores
   )
   model.fit(X_train)
   ```
6. Save model: `joblib.dump(model, "ml_training/artifacts/isolation_forest.joblib")`
7. Print contamination stats to verify: how many samples scored < 0

Add `ml_training/artifacts/` to `.gitignore` (model files are large).

---

### Step 3 — Implement the ML Tool (`tools/ml_tools/isolation_forest.py`)

**Class: `IsolationForestTool(ITool)`**
```
name = "isolation_forest"
description = "Unsupervised ML model trained on historical transaction patterns.
               Detects transactions that are globally unusual across all features."
```

**Constructor:** `__init__(self, model_path: str)`
- Load model on init: `self.model = joblib.load(model_path)`
- Store `FEATURE_COLUMNS` as instance attribute
- Log model load time (should be < 1 second)

**`run(input_data: dict) -> ToolResult`**

Steps:
1. Extract feature values from `input_data` using `FEATURE_COLUMNS` order
2. Handle missing values: `None` → `0` (same strategy as training)
3. Convert to 2D array: `np.array([[v1, v2, ...]]])`
4. Call `self.model.predict(X)` → returns `[1]` (normal) or `[-1]` (anomaly)
5. Call `self.model.decision_function(X)` → returns raw anomaly score
   - More negative = more anomalous (typically ranges -0.5 to +0.5)
6. Normalize score to 0.0–1.0:
   ```python
   # decision_function returns negative scores for anomalies
   # Clip and normalize: more negative = higher anomaly score
   raw = -decision_score          # Invert: higher = worse
   score = float(np.clip((raw + 0.5) / 1.0, 0.0, 1.0))
   ```
7. Return `ToolResult(score=score, is_anomaly=(prediction == -1),
                      raw_output={"decision_score": decision_score, "prediction": prediction})`

**Graceful fallback when model not trained yet:**
```python
if not os.path.exists(model_path):
    logger.warning("Isolation Forest model not found. Returning neutral score.")
    return ToolResult(score=0.5, is_anomaly=False,
                      raw_output={"error": "model_not_trained"}, confidence=0.0)
```

---

### Step 4 — Register in DI (`api/dependencies.py`)

```python
_isolation_forest: IsolationForestTool | None = None

def get_isolation_forest() -> ITool:
    global _isolation_forest
    if _isolation_forest is None:
        path = settings.ISOLATION_FOREST_MODEL_PATH
        _isolation_forest = IsolationForestTool(model_path=path)
    return _isolation_forest
```

Add to `config.py`:
```
ISOLATION_FOREST_MODEL_PATH: str = "ml_training/artifacts/isolation_forest.joblib"
```

---

### Step 5 — Retraining Endpoint (Optional for Phase 2)

```
POST /api/v1/models/train/isolation-forest
```
- Triggers `ml_training/train_isolation_forest.py` as a subprocess or background task
- Reloads the model after training completes
- Returns `{ "status": "trained", "training_samples": N, "duration_seconds": T }`

For now, a CLI script is fine. The endpoint is a Phase 2 enhancement.

---

### Step 6 — Unit Tests (`tests/test_isolation_forest.py`)

- **`test_model_loads`** — model file exists after training script runs
- **`test_predict_normal`** — clearly normal transaction returns `is_anomaly=False`
- **`test_predict_anomaly`** — extreme outlier (amount=999999) returns `is_anomaly=True`
- **`test_model_not_found_graceful`** — missing model path returns neutral score, no crash
- **`test_feature_order_consistent`** — `FEATURE_COLUMNS` in tool matches training script

---

## 3. 🎨 Frontend Plan (Next.js)

No new page for this feature. The ML score appears in F8 (Anomaly Detail).

Prepare the `<ScoreBar>` component from F3/F4 — it will display the ML score too.

Add an ML-specific badge component for use in the anomaly table later:
**File:** `src/components/anomalies/MLBadge.tsx`
```typescript
interface MLBadgeProps {
  isAnomaly: boolean;
  confidence: number;
}
```
Renders:
- `is_anomaly=true`: red badge "ML Flagged"
- `is_anomaly=false`: gray badge "ML Normal"

---

## 4. 🔄 Integration Flow

```
Offline (one-time before deployment):
  python ml_training/train_isolation_forest.py
      ↓
  model saved to artifacts/isolation_forest.joblib

Runtime:
  FastAPI starts → IsolationForestTool loads model into memory
      ↓
  InvestigatorAgent calls isolation_forest_tool.run(feature_dict)
      ↓
  predict() + decision_function() → ToolResult(score, is_anomaly)
      ↓
  Score passed to Hybrid Scoring (F6)
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Training on too little data** — Isolation Forest needs at least 1,000 samples to generalize; warn and skip training if dataset is smaller
2. **Feature order mismatch** — the feature vector must be in EXACTLY the same column order at training and inference; use a shared `FEATURE_COLUMNS` constant imported by both files
3. **Not normalizing `decision_function` output** — raw scores are not 0–1; must clip and scale before returning `ToolResult.score`
4. **Loading the model on every request** — load once at startup via DI singleton; joblib deserialization is slow
5. **Committing model `.joblib` files to git** — they can be hundreds of MB; use `.gitignore` and document how to regenerate

---

## 6. ✅ Definition of Done

- [ ] Training script runs without errors on the dev dataset
- [ ] Model file is created at configured path
- [ ] `IsolationForestTool.run()` returns `ToolResult` with `score` in range 0.0–1.0
- [ ] Missing model file returns neutral score (no crash)
- [ ] Feature columns list is identical in training script and tool class
- [ ] Score for extreme outlier (e.g., 100x user average amount) is > 0.7
- [ ] Model loads in < 2 seconds at FastAPI startup
- [ ] All 5 unit tests pass
