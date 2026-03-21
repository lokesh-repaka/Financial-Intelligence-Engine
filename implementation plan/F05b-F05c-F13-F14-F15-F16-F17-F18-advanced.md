# Advanced & Future Features
# F5b — Autoencoder | F5c — LSTM | F13 — Multi-Tenant | F14 — Auth
# F15 — Scheduled Processing | F16 — Export | F17 — AI Copilot | F18 — WebSocket

> All features below are Phase 2–4. Build core features (F1–F11) first.

---

# ═══════════════════════════════════════════════
# F5b — AUTOENCODER (Deep Anomaly Detection) ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Train an Autoencoder neural network that learns to reconstruct "normal" transactions.
Transactions with high reconstruction error are anomalies.

**Input:** Same 8-feature vector as Isolation Forest (F5)
**Output:** `ToolResult` with `score` based on reconstruction error (MSE)

---

## 2. 🧩 Backend Plan

### Offline Training (`ml_training/train_autoencoder.py`)

Architecture:
```
Input (8) → Dense(32, relu) → Dense(16, relu) → Dense(8, relu)   [Encoder]
         → Dense(16, relu) → Dense(32, relu) → Dense(8, linear) [Decoder]
```

Training:
- Use PyTorch or Keras (choose one, document the choice)
- Train ONLY on normal transactions (filter: `hybrid_score < 40`)
- Loss: Mean Squared Error (MSE) between input and reconstructed output
- Early stopping on validation loss
- Save: `model.save("ml_training/artifacts/autoencoder.pt")`
- Save `scaler.joblib` (StandardScaler fitted on training data)

Anomaly threshold: compute the 95th percentile of reconstruction errors on training data.
Store this value as `reconstruction_threshold` alongside the model.

---

### Tool Implementation (`tools/ml_tools/autoencoder.py`)

**Class: `AutoencoderTool(ITool)`**

`run(input_data: dict) -> ToolResult`:
1. Scale features using saved `StandardScaler`
2. Forward pass through encoder+decoder
3. Compute MSE between input and reconstruction
4. `score = min(mse / reconstruction_threshold, 1.0)`
5. `is_anomaly = mse > reconstruction_threshold`

Key difference from Isolation Forest: Autoencoder focuses on **subtle** deviations;
high MSE = features that are structurally unlike anything seen in normal data.

---

### Integration into Investigator Agent

Add to `InvestigatorAgent.__init__()`:
```python
autoencoder_tool: ITool   # injected via DI
```

Call it in `_execute_tools()` alongside the others.
Update `_compute_hybrid_score()` to use new weight if autoencoder is available:
```python
if autoencoder_available:
    hybrid = 0.35*rule + 0.25*stat + 0.25*ml + 0.15*autoencoder
```

---

## 3. ⚠️ Common Mistakes to Avoid

1. **Training on ALL data including anomalies** — the autoencoder learns "normal"; if anomalies are included, it learns to reconstruct them too
2. **Not saving the StandardScaler** — if you fit a new scaler at inference, the scaling will differ from training and all predictions will be wrong
3. **Using a fixed reconstruction threshold** — compute dynamically from training data percentiles, not a hardcoded value

## 4. ✅ Definition of Done (F5b)

- [ ] Training script completes without errors on >1000 normal transactions
- [ ] `AutoencoderTool` implements `ITool` fully
- [ ] Extreme anomaly returns `score > 0.8`
- [ ] Normal transaction returns `score < 0.3`
- [ ] StandardScaler saved and loaded correctly


---


# ═══════════════════════════════════════════════
# F5c — LSTM TIME-SERIES (Trend Anomaly Detection) ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Detect gradual behavioral shifts that point-in-time models miss.
Example: A user's spending was $100/week for 6 months, then $900/week for 2 weeks.
No single transaction triggers a rule, but the trend is anomalous.

**Input:** Sequence of last N transactions for a user (time-ordered)
**Output:** `ToolResult` with prediction error for the NEXT expected amount

---

## 2. 🧩 Backend Plan

### Offline Training (`ml_training/train_lstm.py`)

Architecture:
```
Input: (sequence_length=30, features=3)   # amount, day_of_week, txn_count_24h
LSTM(hidden=64) → LSTM(hidden=32) → Dense(1)
Output: predicted next transaction amount
```

Training:
- Per-user sliding window: for each user, create sequences of 30 transactions
- Target: the 31st transaction's amount
- Train only on users with ≥ 50 transactions (enough for a sequence)
- Loss: MAE (Mean Absolute Error) — more robust to amount outliers than MSE

Anomaly detection: if `|actual - predicted| > 2 × training_MAE`, it's anomalous.

---

### Tool Implementation (`tools/ml_tools/lstm_forecaster.py`)

**Class: `LSTMForecasterTool(ITool)`**

`run(input_data: dict) -> ToolResult`:
- `input_data` must include: `user_id`, `transaction_id` (to look up recent history)
- Load last 30 transactions for the user from DB (requires `ITransactionRepo` in constructor)
- Build sequence tensor
- Predict next amount
- Compute prediction error
- `score = min(abs(actual - predicted) / (2 * training_mae), 1.0)`

Note: This tool requires a DB lookup — unlike the stateless tools. Inject `ITransactionRepo`.

---

## 3. ⚠️ Common Mistakes to Avoid

1. **Applying LSTM to users with < 30 transactions** — return `score=0.5, confidence=0.0` for insufficient history
2. **Not normalizing amounts before LSTM** — large amount variances (e.g., $1 vs $10,000 users) will dominate training; use per-user MinMaxScaler
3. **Using the LSTM for real-time inference without caching** — loading sequences from DB per transaction is slow; cache recent sequences in Redis

## 4. ✅ Definition of Done (F5c)

- [ ] Training script produces a model file
- [ ] Tool handles < 30 transaction history gracefully (returns low confidence)
- [ ] Gradual spend escalation (20% per week for 8 weeks) triggers anomaly flag


---


# ═══════════════════════════════════════════════
# F13 — MULTI-TENANT SUPPORT ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Ensure complete data isolation between organizations (tenants). Tenant A must never
see Tenant B's data — even if both are in the same PostgreSQL database.

---

## 2. 🧩 Backend Plan

### Database Design

All data tables (`transactions`, `anomalies`, `features`) already have `tenant_id` column.
Add Row-Level Security (RLS) in PostgreSQL:

```sql
ALTER TABLE transactions ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON transactions
    USING (tenant_id = current_setting('app.current_tenant_id')::uuid);
```

Set the session variable in the SQLAlchemy session factory before each query:
```python
await session.execute(
    text("SET LOCAL app.current_tenant_id = :tid"),
    {"tid": str(tenant_id)}
)
```

### Tenant Resolution

Every API request must provide tenant context. Sources (in priority order):
1. JWT token claim `tenant_id` (Phase 2, see F14)
2. `X-Tenant-ID` header (dev/testing only)
3. API key lookup (see F14)

Create a FastAPI dependency `get_current_tenant() -> UUID` that extracts and validates
the tenant from the request. Inject into every route that touches DB.

### Tenant Model

Add a `TenantConfig` ORM model (referenced in F11 materiality filter).

---

## 3. ⚠️ Common Mistakes to Avoid

1. **Forgetting `tenant_id` filter in new queries** — RLS is a safety net, not a substitute for explicit filtering; always filter in application code too
2. **Sharing ML models across tenants** — Isolation Forest trained on Tenant A's data must not be used for Tenant B; store model paths per-tenant or use one shared model trained on anonymized cross-tenant data

## 4. ✅ Definition of Done (F13)

- [ ] RLS policies applied to all data tables
- [ ] Tenant A query returns 0 rows from Tenant B's data (verified by test)
- [ ] `get_current_tenant()` dependency rejects requests with no valid tenant context


---


# ═══════════════════════════════════════════════
# F14 — API KEY AUTH + JWT ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Secure all API endpoints. Support two auth methods:
- **API Key** (for programmatic access / integrations)
- **JWT** (for browser sessions / future user login)

---

## 2. 🧩 Backend Plan

### API Key Auth (`core/security.py`)

Tenants are created with a generated API key (UUID v4, stored hashed with bcrypt).
Auth flow:
1. Client sends `Authorization: Bearer <api_key>` header
2. FastAPI dependency `get_current_tenant_from_api_key()`:
   - Extract key from header
   - Hash it and look up in `tenants.api_key`
   - Return tenant if found and `is_active=True`
   - Raise 401 if not found or inactive

### JWT Auth (Browser Sessions)

For the Next.js dashboard (future user login):
1. Client sends `POST /api/v1/auth/token` with API key
2. Server returns short-lived JWT (15 min expiry) + refresh token (7 days)
3. JWT payload: `{ tenant_id, exp, iat }`
4. Client sends `Authorization: Bearer <jwt>` for subsequent requests
5. FastAPI dependency validates JWT signature using `python-jose`

### Protected Routes

Apply auth dependency to ALL routes except:
- `GET /health`
- `POST /api/v1/auth/token`
- `GET /api/v1/docs` (Swagger, dev only)

```python
# In dependencies.py
async def require_auth(request: Request) -> UUID:
    # Try JWT first, then API key
    # Returns tenant_id on success, raises 401 on failure
```

Add to `config.py`:
```
JWT_SECRET_KEY: str
JWT_ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
REFRESH_TOKEN_EXPIRE_DAYS: int = 7
```

---

## 3. 🎨 Frontend Plan

For MVP: No login page. Use API key in `.env.local`:
```
NEXT_PUBLIC_API_KEY=your_key_here
```

Axios interceptor adds header:
```typescript
config.headers['Authorization'] = `Bearer ${process.env.NEXT_PUBLIC_API_KEY}`;
```

For production: add a `src/app/login/page.tsx` with an API key input form.

---

## 4. ⚠️ Common Mistakes to Avoid

1. **Storing API keys in plaintext** — always hash with bcrypt before storing
2. **Long-lived JWTs** — 15-minute expiry; use refresh tokens for session continuity
3. **Putting `NEXT_PUBLIC_API_KEY` in git** — add to `.gitignore` and document that operators must set this env var manually

## 5. ✅ Definition of Done (F14)

- [ ] Unauthenticated request to any data endpoint returns 401
- [ ] Valid API key in header returns 200
- [ ] Invalid API key returns 401 (not 404 — don't reveal tenant existence)
- [ ] JWT expires after 15 minutes and returns 401


---


# ═══════════════════════════════════════════════
# F15 — SCHEDULED PROCESSING (Celery + Redis) ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Allow large dataset processing (100k+ rows) to run as background jobs,
and support scheduled (cron) re-analysis on a recurring basis.

---

## 2. 🧩 Backend Plan

### Setup

Add to `docker-compose.yml`:
- `redis` service: image `redis:7-alpine`, port `6379`
- `celery_worker` service: runs `celery -A app.worker worker --loglevel=info`

Install: `celery[redis]`, `redis`

### Task Definition (`app/worker.py`)

```python
from celery import Celery
app = Celery('finance', broker=settings.REDIS_URL, backend=settings.REDIS_URL)

@app.task(bind=True, max_retries=3)
def run_full_pipeline(self, tenant_id: str):
    # 1. Feature engineering (F2)
    # 2. For each transaction: run InvestigatorAgent (F6/F7)
    # 3. Update report cache (F10)
    # Retry with exponential backoff on failure
```

### Scheduled Tasks (`app/celery_beat.py`)

```python
app.conf.beat_schedule = {
    'daily-reanalysis': {
        'task': 'app.worker.run_full_pipeline',
        'schedule': crontab(hour=2, minute=0),  # Run at 2 AM UTC daily
        'args': (TENANT_ID,)
    }
}
```

### Status Polling

`POST /api/v1/pipeline/run` → returns `{ job_id }` (Celery task ID)
`GET /api/v1/pipeline/status/{job_id}` → polls Celery result backend:
```python
task = AsyncResult(job_id)
return { "status": task.status, "progress": task.info.get("progress", 0) }
```

---

## 3. ⚠️ Common Mistakes to Avoid

1. **Not setting `max_retries`** — infinite retry loops on persistent failures will block the worker queue
2. **Passing large objects to Celery tasks** — pass IDs only (e.g., `tenant_id`); fetch data inside the task
3. **Running `celery beat` and `celery worker` in the same process** — use separate containers

## 4. ✅ Definition of Done (F15)

- [ ] `POST /pipeline/run` returns `job_id` immediately (non-blocking)
- [ ] `GET /pipeline/status/{job_id}` returns live progress (0–100)
- [ ] Job retries on failure (max 3 times)
- [ ] Scheduled job runs at configured time (verify in Celery Beat logs)


---


# ═══════════════════════════════════════════════
# F16 — EXPORT (PDF / CSV Reports) ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Allow users to download anomaly data and reports in CSV or PDF format.

---

## 2. 🧩 Backend Plan

### CSV Export

**`GET /api/v1/anomalies/export/csv`** (same filters as list endpoint)

Service logic:
1. Run the same query as `list_paginated()` but without pagination limit
2. Convert to pandas DataFrame
3. Call `df.to_csv(index=False)` → `io.StringIO`
4. Return `StreamingResponse(content, media_type="text/csv",
   headers={"Content-Disposition": "attachment; filename=anomalies_export.csv"})`

### PDF Report Export

**`GET /api/v1/reports/export/pdf?type=daily&date=2026-03-18`**

Use `reportlab` or `WeasyPrint`:
1. Generate the report data (reuse F10 service)
2. Build HTML template string with the data
3. Convert HTML → PDF using WeasyPrint
4. Return `StreamingResponse` with `media_type="application/pdf"`

---

## 3. 🎨 Frontend Plan

- Add "Export CSV" button to Anomaly List page (passes current filter params)
- Add "Download PDF" button to each Report view
- Both trigger a direct file download via `window.open(url)` or `<a href download>`

---

## 4. ✅ Definition of Done (F16)

- [ ] CSV download contains all columns from the anomaly list
- [ ] CSV respects active filters
- [ ] PDF opens in browser and displays correctly
- [ ] Download works for datasets up to 50k rows without timeout


---


# ═══════════════════════════════════════════════
# F17 — AI COPILOT / CHAT AGENT (Text-to-SQL) ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Let users query their data in plain English. The SQL Copilot Agent converts the
question to SQL, executes it, and returns a formatted answer.

**Example:**
> User: "Show me the top 5 vendors with the highest average anomaly score this month"
> Agent: Generates SQL → executes → "Vendor XYZ averaged 82.4/100 across 14 flagged transactions..."

---

## 2. 🧩 Backend Plan

### Agent (`agents/sql_copilot_agent.py`)

**Class: `SQLCopilotAgent(IAgent)`**

`run(context: AgentContext) -> AgentResult`:
- `context.raw_data["question"]` = user's natural language question

Steps:
1. Build schema context (table names, columns, sample values — NO data)
2. Call LLM: `complete(system=SCHEMA_SYSTEM_PROMPT, user=question)`
3. Parse SQL from LLM response
4. **Validate SQL before executing:**
   - Must be `SELECT` only (no INSERT/UPDATE/DELETE/DROP)
   - Must include `tenant_id = :tenant_id` filter
   - Use `sqlparse` to parse and validate AST
5. Execute via `session.execute(text(sql), {"tenant_id": tenant_id})`
6. Format results as markdown table
7. Optionally: call LLM again to generate a one-sentence summary of the results

### System Prompt for SQL Generation

```
You are a PostgreSQL expert for a financial anomaly detection system.
Generate a single SELECT query for the following schema:
- transactions: id, amount, date, user_id, account_id, vendor_id, transaction_type, tenant_id
- anomalies: transaction_id, rule_score, stat_score, ml_score, hybrid_score, risk_level, agent_narrative
- features: transaction_id, z_score, deviation_ratio, is_weekend, txn_count_last_24h

Rules:
1. ALWAYS include WHERE tenant_id = '{{tenant_id}}' on any transactions query
2. Return ONLY the SQL — no explanation, no markdown
3. Use JOINs freely. Limit results to 50 rows maximum.
4. Never use DELETE, UPDATE, INSERT, DROP, TRUNCATE, or CREATE.
```

### Endpoint

```
POST /api/v1/copilot/chat
Body: { "question": "string", "conversation_history": [{"role": "user"|"assistant", "content": "..."}] }
Response: { "answer": "string", "sql_used": "string", "result_count": int }
```

Multi-turn: include `conversation_history` so the agent has context from previous questions.

---

## 3. 🎨 Frontend Plan

**Page:** `src/app/copilot/page.tsx`

**Components:**
```
src/components/ai/ChatMessage.tsx       # User and assistant message bubbles
src/components/ai/ChatInput.tsx         # Text input + Send button
src/components/ai/SQLPreview.tsx        # Expandable "View SQL" section under each answer
```

Layout: Full-height chat interface (like a messaging app).
- Messages stack top-to-bottom
- User message: right-aligned, blue bubble
- Assistant message: left-aligned, gray bubble
- Below assistant message: collapsible `<SQLPreview>` showing the generated SQL

Chat history stored in React state (not persisted on refresh for MVP).

---

## 4. ⚠️ Common Mistakes to Avoid

1. **Executing LLM-generated SQL without validation** — always parse and validate the SQL AST before executing; one bad prompt could expose other tenants' data
2. **Not including tenant_id in the system prompt** — inject it into the prompt itself, not just as a runtime check
3. **No result limit** — always add `LIMIT 50` fallback if the LLM omits it

## 5. ✅ Definition of Done (F17)

- [ ] Question about vendors returns correct data
- [ ] SQL without `tenant_id` filter is rejected (not executed)
- [ ] `DELETE`/`UPDATE` attempts are rejected before execution
- [ ] `<SQLPreview>` shows the exact SQL that was run
- [ ] Multi-turn: follow-up question ("now filter by High risk only") works correctly


---


# ═══════════════════════════════════════════════
# F18 — WEBSOCKET LIVE AGENT TRACKING ✅
# ═══════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Show users the Investigator Agent's "thought process" in real-time as it analyzes
transactions — instead of a static loading spinner.

**Example live stream:**
```
⚙️  Loading transaction features...
🔍  Running Rule Engine — score: 0.52
📈  Running Statistical Engine — score: 0.28
🤖  Running ML Model — score: 0.48
🧮  Hybrid score: 43.6 → Medium risk
✍️  Generating explanation...
✅  Analysis complete
```

---

## 2. 🧩 Backend Plan

### WebSocket Endpoint (`api/v1/pipeline.py`)

```python
@router.websocket("/pipeline/ws/{tenant_id}")
async def pipeline_websocket(websocket: WebSocket, tenant_id: UUID):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            # data = { "action": "analyze", "transaction_ids": [...] }
            async for thought in investigator_agent.stream_run(context):
                await websocket.send_json({
                    "type": thought.step_type,      # "thought"|"action"|"observation"
                    "content": thought.content,
                    "transaction_id": str(context.transaction_id),
                })
            await websocket.send_json({ "type": "complete" })
    except WebSocketDisconnect:
        pass
```

### `stream_run()` in `InvestigatorAgent`

Convert `run()` to an `async generator` that yields `AgentLog` objects as each step
completes, instead of returning all at once.

```python
async def stream_run(self, context) -> AsyncGenerator[AgentLog, None]:
    yield AgentLog(step_type="thought", content="Loading features...")
    features = await self._load_features(context.transaction_id)

    yield AgentLog(step_type="action", content="Calling Rule Engine...")
    rule_result = self.rule_tool.run(features)
    yield AgentLog(step_type="observation", content=f"Rule score: {rule_result.score:.2f}")
    # ... etc
```

---

## 3. 🎨 Frontend Plan

**Hook:** `src/hooks/useAgentSocket.ts`

```typescript
const { thoughts, status, connect, disconnect } = useAgentSocket(tenantId);
```

Internally: creates a `WebSocket`, listens for JSON messages, appends to `thoughts` array.

**Component:** `src/components/ai/AgentThoughtTrail.tsx` (already defined in F8)
Now it receives live streaming thoughts instead of static data.

Show on the Upload page and Dashboard while analysis is running.

---

## 4. ⚠️ Common Mistakes to Avoid

1. **Not handling `WebSocketDisconnect`** — if the browser tab closes mid-analysis, the exception must be caught or the server will crash
2. **Sending too many messages** — don't stream every internal variable; only emit meaningful reasoning steps
3. **No reconnection logic** — browser WebSocket connections drop; implement exponential backoff reconnect in `useAgentSocket`

## 5. ✅ Definition of Done (F18)

- [ ] WebSocket connection established on analysis start
- [ ] At least 5 distinct thought events streamed per transaction
- [ ] Browser tab close does not crash FastAPI
- [ ] `AgentThoughtTrail` component shows messages appearing one-by-one (not all at once)
- [ ] Reconnects automatically after connection drop (max 3 retries)
