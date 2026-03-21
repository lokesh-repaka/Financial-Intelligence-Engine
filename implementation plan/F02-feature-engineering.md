# F2 — Feature Engineering (Behavioral, Statistical & Time Features) ✅

> **Priority:** P0
> **Status:** ✅ Done
> **Depends on:** F12 (DB), F1 (transactions must exist in DB)
> **Blocks:** F3, F4, F5, F6 (engines need features to score)

---

## 1. 🎯 Feature Goal

For every transaction in the database, compute a rich set of derived features and store
them in the `features` table. These features are the numerical inputs that power all
downstream detection engines (rule, statistical, ML).

**Input:** Rows from `transactions` table for a given tenant
**Output:** One row per transaction in the `features` table

Features to compute (5 categories):

| Category       | Features                                                     |
|----------------|--------------------------------------------------------------|
| Time           | `day_of_week`, `is_weekend`, `is_month_end`, `hour_of_day`  |
| Behavioral     | `amount_vs_user_avg`, `user_avg_amount`, `user_std_amount`  |
| Statistical    | `z_score`, `rolling_avg_30d`, `deviation_ratio`             |
| Frequency      | `txn_count_last_24h`, `txn_count_last_7d`, `freq_ratio`     |
| Cross-Entity   | `amount_vs_vendor_avg`, `amount_vs_account_avg`             |

---

## 2. 🧩 Backend Plan (FastAPI)

### API Endpoint

| Field    | Value                                         |
|----------|-----------------------------------------------|
| URL      | `POST /api/v1/pipeline/features`              |
| Method   | POST                                          |
| Purpose  | Trigger feature computation for a tenant/batch|

**Request body:**
```json
{ "tenant_id": "uuid", "recompute_all": false }
```

**Response:**
```json
{
  "success": true,
  "data": { "features_computed": 1500, "duration_seconds": 4.2 }
}
```

---

### Step 1 — Create Feature Schema (`domain/schemas/feature.py`)

```python
FeatureRecord (Pydantic):
  transaction_id: UUID
  z_score: float | None
  rolling_avg_30d: Decimal | None
  deviation_ratio: float | None
  user_avg_amount: Decimal | None
  user_std_amount: Decimal | None
  amount_vs_user_avg: float | None
  amount_vs_vendor_avg: float | None
  amount_vs_account_avg: float | None
  day_of_week: int             # 0=Monday, 6=Sunday
  hour_of_day: int             # 0–23
  is_weekend: bool
  is_month_end: bool
  txn_count_last_24h: int | None
  txn_count_last_7d: int | None
  freq_ratio: float | None
```

---

### Step 2 — Create the Feature Pipeline Service (`services/feature_pipeline.py`)

This is a pure Python service — no LLM, no ML. Uses Pandas/NumPy only.

#### Class: `FeaturePipeline`
**Constructor:** `__init__(self, txn_repo: ITransactionRepo, feature_repo: IFeatureRepo)`

---

#### Method A: `compute_time_features(df: pd.DataFrame) -> pd.DataFrame`

Add columns directly to the DataFrame:
- `day_of_week = df['date'].dt.dayofweek` (Monday=0)
- `hour_of_day = df['date'].dt.hour`
- `is_weekend = df['day_of_week'].isin([5, 6])`
- `is_month_end = df['date'].dt.is_month_end`

Return df with new columns appended.

---

#### Method B: `compute_behavioral_features(df: pd.DataFrame) -> pd.DataFrame`

Group by `user_id` across the full DataFrame:
```python
user_stats = df.groupby('user_id')['amount'].agg(
    user_avg_amount='mean',
    user_std_amount='std'
).reset_index()
df = df.merge(user_stats, on='user_id', how='left')
df['amount_vs_user_avg'] = df['amount'] / df['user_avg_amount'].replace(0, np.nan)
```

Repeat for `vendor_id` → `amount_vs_vendor_avg`
Repeat for `account_id` → `amount_vs_account_avg`

Handle NaN from `std` on single-transaction users: fill with 0.

---

#### Method C: `compute_statistical_features(df: pd.DataFrame) -> pd.DataFrame`

Sort by `user_id, date` before computing:

**Z-score per user:**
```python
df['z_score'] = df.groupby('user_id')['amount'].transform(
    lambda x: (x - x.mean()) / x.std() if x.std() > 0 else 0
)
```

**Rolling 30-day average per user:**
- Sort by `user_id, date`
- Use `groupby('user_id')['amount'].rolling('30D', on='date').mean()`
- Shift by 1 to avoid look-ahead (current transaction not in its own average)

**Deviation ratio:**
```python
df['deviation_ratio'] = df['amount'] / df['rolling_avg_30d'].replace(0, np.nan)
```

---

#### Method D: `compute_frequency_features(df: pd.DataFrame) -> pd.DataFrame`

For each transaction, count how many transactions the same user made in:
- Last 24 hours: `txn_count_last_24h`
- Last 7 days: `txn_count_last_7d`

Implementation: Sort by `user_id, date`. For each row, use a backward-looking window.

Efficient approach (avoid O(n²)):
```python
df = df.sort_values(['user_id', 'date'])
df['txn_count_last_24h'] = (
    df.groupby('user_id')
    .apply(lambda g: g['date'].expanding().apply(
        lambda x: ((x.iloc[-1] - x) <= pd.Timedelta('1D')).sum() - 1
    ))
    .reset_index(level=0, drop=True)
)
```
Note: For large datasets (>50k rows), use a different approach: precompute a sorted
index and use `searchsorted()` for O(n log n) performance.

**Frequency ratio:**
```python
user_baseline = df.groupby('user_id')['txn_count_last_7d'].transform('median')
df['freq_ratio'] = df['txn_count_last_7d'] / user_baseline.replace(0, 1)
```

---

#### Method E: `run(tenant_id: UUID, recompute_all: bool) -> dict`

Orchestrates A through D:
1. Load all transactions for tenant via `txn_repo.get_by_tenant()`
2. Convert to DataFrame
3. Call A → B → C → D in order (each returns enriched df)
4. Convert final df rows to `FeatureRecord` Pydantic models
5. Call `feature_repo.bulk_upsert(records)` — update if exists, insert if new
6. Return `{ "features_computed": len(df), "duration_seconds": elapsed }`

---

### Step 3 — Create the Pipeline Route (`api/v1/pipeline.py`)

```python
@router.post("/features", response_model=APIResponse[dict])
async def compute_features(
    body: FeatureRequest,
    pipeline: FeaturePipeline = Depends(get_feature_pipeline),
    request: Request,
):
    result = await pipeline.run(body.tenant_id, body.recompute_all)
    return success_response(result, request.state.request_id)
```

---

### Step 4 — Auto-trigger after Ingestion

In `api/v1/upload.py`, after successful ingestion, call feature pipeline:
```python
# After agent.run() succeeds:
background_tasks.add_task(feature_pipeline.run, tenant_id, recompute_all=False)
```
Use FastAPI `BackgroundTasks` so the upload response returns immediately.

---

### Edge Cases to Handle

| Case | Handling |
|------|----------|
| User with only 1 transaction | `std = 0`, `z_score = 0`, `freq_ratio = 1.0` |
| `amount = 0` | `deviation_ratio = null`, log a warning |
| `date` timezone inconsistency | Normalize all to UTC in feature pipeline before computation |
| Rolling window on <30 days of data | Use available data — pandas `min_periods=1` |
| Very large tenant (>500k rows) | Use Dask for the groupby operations instead of pandas |

---

## 3. 🎨 Frontend Plan (Next.js)

No standalone page for this feature. Features are computed automatically after upload
and displayed inside the Anomaly Detail page (F8) and Model Insights (F9).

One small UI addition: after upload completes, show a secondary loading indicator:
```
✓ 1,500 rows ingested
⚙️  Computing features... (this runs in background)
```

Implement this in `<UploadProgress>` using a second status prop: `featureStatus`.

---

## 4. 🔄 Integration Flow

```
Upload completes (F1)
      ↓
BackgroundTask: feature_pipeline.run(tenant_id)
      ↓
Load transactions from DB (txn_repo)
      ↓
Pandas DataFrame → compute_time_features()
                 → compute_behavioral_features()
                 → compute_statistical_features()
                 → compute_frequency_features()
      ↓
bulk_upsert into features table
      ↓
Features ready for F3, F4, F5 engines
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Look-ahead bias in rolling average** — always shift by 1 period so a transaction's
   own amount isn't included in its rolling average
2. **Not normalizing timezones** — mixing naive and timezone-aware datetimes crashes pandas
   rolling window operations
3. **Integer division for `freq_ratio`** — ensure division is float: `int / int = 0` in Python 2;
   use `float()` cast or `/ 1.0`
4. **Running feature computation synchronously on large datasets** — always use
   `BackgroundTasks` or Celery for datasets > 10k rows
5. **Overwriting features on re-upload** — use `bulk_upsert` (insert or update on conflict),
   not plain `bulk_insert`

---

## 6. ✅ Definition of Done

- [ ] After upload, `features` table has one row per transaction
- [ ] `z_score` is null for users with a single transaction (not 0 or NaN)
- [ ] `is_weekend` is `True` for Saturday/Sunday transactions
- [ ] `is_month_end` is `True` for last day of month
- [ ] `rolling_avg_30d` does not include the current transaction's amount
- [ ] `txn_count_last_24h` counts correctly for high-frequency test data
- [ ] Pipeline handles 10k transactions in under 10 seconds
- [ ] Re-running pipeline updates existing feature rows (no duplicates)
- [ ] Users with 1 transaction have `freq_ratio = 1.0`, not a crash
