# 🔄 Continuous Learning & Advanced MLOps
# F26 — Continuous Learning Loop (User Feedback) | F27 — Incremental Retraining & Advanced Triggers

> **Category:** MLOps & Continuous Learning
> **Build After:** F20-F25 (Core MLOps infrastructure)
> **Purpose:** Turn user feedback into a data flywheel and optimize model updates for production efficiency.

---

## 📋 Build Order

```
F26 (User Feedback Loop)   ← capture labels from auditors
      ↓
F27 (Advanced Triggers)    ← automate retraining based on feedback/drift
      ↓
F27b (Incremental Learning) ← optimize DL model updates (LSTM/Autoencoder)
```

---

# ═══════════════════════════════════════════════════════
# F26 — CONTINUOUS LEARNING LOOP (USER FEEDBACK)
# ═══════════════════════════════════════════════════════

## 1. 🎯 Feature Goal

Allow auditors to provide feedback on flagged anomalies ("Thumbs Up" for true positives, "Thumbs Down" for false positives). This feedback is then used to retrain models so they learn specifically what "normal" looks like for a particular company.

**Input:** Auditor clicks "False Positive" on the dashboard.
**Output:**
- Feedback stored in `anomaly_feedback` table.
- Next retraining run includes these labels to "teach" the model.
- Model performance improves over time for specific tenant behavior.

---

## 2. 🧩 Backend Plan

### Step 1 — Database Schema (`app/domain/models/anomaly_feedback.py`)

```python
class AnomalyFeedback(Base):
    __tablename__ = "anomaly_feedback"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    anomaly_id = Column(UUID(as_uuid=True), ForeignKey("anomalies.id"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    feedback_type = Column(String, nullable=False) # 'TRUE_POSITIVE', 'FALSE_POSITIVE'
    comment = Column(Text, nullable=True)
    is_processed = Column(Boolean, default=False) # Has it been used in a retraining run?
    created_at = Column(DateTime, default=datetime.utcnow)
```

### Step 2 — API Endpoint (`app/api/v1/anomalies.py`)

```python
@router.post("/{anomaly_id}/feedback")
async def submit_anomaly_feedback(
    anomaly_id: UUID,
    feedback: FeedbackCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    # Store feedback in DB
    # If feedback_type is FALSE_POSITIVE, mark the transaction in the next training set
    # as "Normal" even if the model originally thought it was an outlier.
```

### Step 3 — Update Training Data Logic (`ml_training/export_training_data.py`)

Modify the data export to incorporate feedback:
1. Join with `anomaly_feedback`.
2. For "FALSE_POSITIVE" feedback, ensure the label in the training set is `0` (Normal).
3. For "TRUE_POSITIVE", ensure it's treated as a confirmed anomaly (useful for supervised models like XGBoost if we add them later).

---

## 3. 🎨 Frontend Plan (Next.js)

**Component: `AnomalyFeedbackActions`**
- Add to the Anomaly Detail Modal.
- Buttons: 👍 (Correctly Flagged) | 👎 (False Positive).
- If 👎 is clicked, show a small text area for "Why?".

**State Management:**
- Optimistically update UI to show "Feedback Submitted".
- Disable buttons after submission.

---

# ═══════════════════════════════════════════════════════
# F27 — ADVANCED TRIGGERS & RETRAINING STRATEGIES
# ═══════════════════════════════════════════════════════

## 1. 🎯 Feature Goal

Move beyond simple manual scripts to a fully automated system that decides *when* and *how* to retrain.

---

## 2. 🧩 Backend Plan

### Step 1 — Incremental Learning (Strategy)

**Isolation Forest:**
- Since it's fast (~seconds for 100k rows), we continue with **Full Retraining**.
- Strategy: Load old data + new data + feedback labels → Fit new model.

**Autoencoder / LSTM (Deep Learning):**
- These take longer (minutes/hours).
- **Incremental Strategy:**
  - Load the latest "Production" model weights.
  - Use `optimizer.load_state_dict()`.
  - Train for a small number of epochs (e.g., 5-10) only on the *new* data + recent feedback.
  - This is "Fine-Tuning" the model rather than starting from zero.

### Step 2 — Automated Triggers (Implementation)

Add `app/worker/retraining_tasks.py`:

```python
@celery_app.task
def evaluate_retraining_triggers(tenant_id: str):
    # 1. Schedule-based: Check if it's Sunday at 2 AM
    
    # 2. Threshold-based:
    new_txns = db.query(Transaction).filter(Transaction.tenant_id == tenant_id, Transaction.created_at > last_train_date).count()
    if new_txns > 10000:
        trigger_full_retrain.delay(tenant_id)

    # 3. Performance-based (Drift):
    drift_score = get_latest_drift_score(tenant_id)
    if drift_score > 0.35:
        trigger_full_retrain.delay(tenant_id)
```

### Step 3 — Model Versioning & Promotion Logic

In the `retrain` pipeline:
1. Train Version `V_NEW`.
2. Run `evaluate_model(V_NEW)` vs `evaluate_model(V_PROD)` on a **Validation Set**.
3. **Validation Set** must include recent "False Positives" from F26 to ensure they are now handled correctly.
4. If `Metrics(V_NEW) > Metrics(V_PROD)`, auto-promote to `Staging`.
5. Send notification to Auditor for final "Production" promotion.

---

## 4. 🔗 Retraining Route

**`POST /api/v1/ml/retrain`**
- Parameters: `force=True`, `type='full' | 'incremental'`.
- Allows manual override of the automation if a critical data issue is found.

---

## 6. ✅ Definition of Done

- [x] Feedback table exists and captures 👍/👎.
- [x] Frontend buttons visible and functional in anomaly modal.
- [x] `ml_training/train_isolation_forest.py` uses feedback labels.
- [x] Celery task evaluates triggers (10k txns / drift / Sunday schedule).
- [x] `/api/v1/models/train` endpoint functional with incremental/full support.
- [x] LSTM/Autoencoder can be fine-tuned without full reset (Incremental Learning).
