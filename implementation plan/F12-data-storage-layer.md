# F12 — Data Storage Layer (PostgreSQL + SQLAlchemy + Repository Pattern) ✅

> **Priority:** P0 — Build this FIRST. Every other feature depends on it.
> **Status:** ✅ Done
> **Depends on:** Nothing
> **Blocks:** F1, F2, F3, F4, F5, F6, F7, F8, F9, F10, F11

---

## 1. 🎯 Feature Goal

Set up the entire database foundation: PostgreSQL via Docker, all SQLAlchemy ORM models,
Alembic migrations, and the Repository Pattern interfaces + concrete implementations.

**Input:** Raw environment variables (DB connection string)
**Output:** A running PostgreSQL database with all tables, indexes, and a clean
data access layer that every other service can import and use.

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — Docker & Environment

Create `docker-compose.yml` at project root with:
- Service: `postgres` using image `postgres:15`
- Port: `5432:5432`
- Volumes: `postgres_data:/var/lib/postgresql/data` (data survives restarts)
- Environment: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` from `.env`
- Optional: `pgAdmin` service for visual DB inspection during dev

Create `.env` (and `.env.example` for git):
```
DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/finance_db
POSTGRES_DB=finance_db
POSTGRES_USER=devuser
POSTGRES_PASSWORD=devpassword
```

Add `.env` to `.gitignore`.

---

### Step 2 — SQLAlchemy Engine & Session (`infrastructure/database/session.py`)

- Create `async_engine` using `create_async_engine(DATABASE_URL, echo=False)`
- Set `pool_size=10`, `max_overflow=20` for production readiness
- Create `AsyncSessionLocal` using `async_sessionmaker(engine, expire_on_commit=False)`
- Export `Base = declarative_base()` — imported by all ORM models

---

### Step 3 — ORM Models (`domain/models/`)

Create one file per table. Every model inherits from `Base`.

#### `transaction.py`
| Column           | Type          | Constraint                    |
|------------------|---------------|-------------------------------|
| `id`             | UUID          | PRIMARY KEY, default uuid4()  |
| `tenant_id`      | UUID          | FK → tenants.id, NOT NULL     |
| `transaction_id` | String(255)   | NOT NULL, unique per tenant   |
| `amount`         | Numeric(18,4) | NOT NULL                      |
| `date`           | DateTime(tz)  | NOT NULL                      |
| `user_id`        | String(255)   | NOT NULL                      |
| `account_id`     | String(255)   | NOT NULL                      |
| `vendor_id`      | String(255)   | NOT NULL                      |
| `transaction_type`| String(100)  | NOT NULL                      |
| `mapped_data`    | JSONB         | nullable (raw LLM mapping)    |
| `raw_csv_row`    | JSONB         | nullable (original CSV row)   |
| `created_at`     | DateTime(tz)  | server_default=NOW()          |

#### `anomaly.py`
| Column            | Type          | Constraint                   |
|-------------------|---------------|------------------------------|
| `id`              | UUID          | PRIMARY KEY                  |
| `transaction_id`  | UUID          | FK → transactions.id, UNIQUE |
| `rule_score`      | Numeric(5,2)  | nullable                     |
| `stat_score`      | Numeric(5,2)  | nullable                     |
| `ml_score`        | Numeric(5,2)  | nullable                     |
| `hybrid_score`    | Numeric(5,2)  | NOT NULL                     |
| `risk_level`      | String(10)    | CHECK IN ('Low','Medium','High') |
| `agent_narrative` | Text          | nullable                     |
| `confidence`      | Numeric(4,3)  | CHECK 0–1                    |
| `tools_used`      | JSONB         | list of tool names used      |
| `is_flagged`      | Boolean       | default False                |
| `created_at`      | DateTime(tz)  | server_default=NOW()         |

#### `feature.py`
| Column               | Type         | Constraint                   |
|----------------------|--------------|------------------------------|
| `transaction_id`     | UUID         | PK, FK → transactions.id     |
| `z_score`            | Numeric(8,4) | nullable                     |
| `rolling_avg_30d`    | Numeric(18,4)| nullable                     |
| `deviation_ratio`    | Numeric(8,4) | nullable                     |
| `amount_vs_user_avg` | Numeric(8,4) | nullable                     |
| `day_of_week`        | Integer      | 0–6                          |
| `is_weekend`         | Boolean      |                              |
| `is_month_end`       | Boolean      |                              |
| `txn_count_last_24h` | Integer      | nullable                     |
| `freq_ratio`         | Numeric(8,4) | nullable                     |
| `created_at`         | DateTime(tz) | server_default=NOW()         |

#### `tenant.py`
| Column       | Type        | Constraint          |
|--------------|-------------|---------------------|
| `id`         | UUID        | PRIMARY KEY         |
| `name`       | String(255) | NOT NULL, UNIQUE    |
| `api_key`    | String(512) | NOT NULL, UNIQUE    |
| `is_active`  | Boolean     | default True        |
| `created_at` | DateTime(tz)| server_default=NOW()|

#### `agent_log.py`
| Column          | Type        | Constraint                     |
|-----------------|-------------|--------------------------------|
| `id`            | UUID        | PRIMARY KEY                    |
| `transaction_id`| UUID        | FK → transactions.id, nullable |
| `agent_name`    | String(100) | NOT NULL                       |
| `step_type`     | String(50)  | 'thought' / 'action' / 'observation' |
| `content`       | Text        | NOT NULL                       |
| `created_at`    | DateTime(tz)| server_default=NOW()           |

#### `report.py`
| Column              | Type         | Constraint          |
|---------------------|--------------|---------------------|
| `id`                | UUID         | PRIMARY KEY         |
| `tenant_id`         | UUID         | FK → tenants.id     |
| `report_date`       | Date         | NOT NULL            |
| `report_type`       | String(20)   | 'daily' / 'weekly' / 'impact' |
| `total_transactions`| Integer      |                     |
| `high_risk_count`   | Integer      |                     |
| `medium_risk_count` | Integer      |                     |
| `low_risk_count`    | Integer      |                     |
| `total_risk_amount` | Numeric(18,4)|                     |
| `created_at`        | DateTime(tz) | server_default=NOW()|

---

### Step 4 — Core Interfaces (`core/interfaces/`)

These are abstract base classes (Python `ABC`). Concrete implementations go in
`infrastructure/database/repositories/`. This enforces **DIP**.

#### `repo_interface.py`
```
ITransactionRepo (ABC):
  + bulk_insert(records: list[dict]) -> int
  + get_by_id(id: UUID) -> Transaction | None
  + list_paginated(page, limit, filters) -> (list[Transaction], int)
  + get_by_tenant(tenant_id, filters) -> list[Transaction]

IAnomalyRepo (ABC):
  + upsert(anomaly_data: dict) -> Anomaly
  + get_by_transaction_id(txn_id) -> Anomaly | None
  + list_paginated(page, limit, filters) -> (list[Anomaly], int)
  + get_summary_stats(tenant_id, date_from, date_to) -> dict

IFeatureRepo (ABC):
  + upsert(feature_data: dict) -> Feature
  + get_by_transaction_id(txn_id) -> Feature | None

IAgentLogRepo (ABC):
  + append_log(log_data: dict) -> AgentLog
  + get_logs_for_transaction(txn_id) -> list[AgentLog]
```

---

### Step 5 — Concrete Repositories (`infrastructure/database/repositories/`)

Each file implements one interface. Example structure for `transaction_repo.py`:
- Class `PostgresTransactionRepo` implements `ITransactionRepo`
- `bulk_insert`: uses `insert().on_conflict_do_nothing()` in batches of 1000
- `list_paginated`: uses SQLAlchemy `select()`, `offset()`, `limit()`, `count()`
- All methods are `async` and accept a `session: AsyncSession` via constructor injection

Repeat for: `anomaly_repo.py`, `feature_repo.py`, `agent_log_repo.py`, `report_repo.py`

---

### Step 6 — Alembic Migrations

```bash
# Inside backend/
alembic init alembic
# Update alembic/env.py to import Base from domain/models/__init__.py
alembic revision --autogenerate -m "initial_schema"
# Manually add indexes to the generated file:
#   idx_transactions_user_id, idx_transactions_date,
#   idx_transactions_account_id, idx_anomalies_risk_level,
#   idx_anomalies_hybrid_score, idx_reports_date
alembic upgrade head
```

---

### Step 7 — Dependency Injection (`api/dependencies.py`)

Use FastAPI `Depends()` to inject repositories:
```python
async def get_db() -> AsyncSession:  # yields session
async def get_transaction_repo(db=Depends(get_db)) -> ITransactionRepo:
    return PostgresTransactionRepo(db)
async def get_anomaly_repo(db=Depends(get_db)) -> IAnomalyRepo:
    return PostgresAnomalyRepo(db)
```
Routes import these functions — never import concrete repo classes directly.

---

## 3. 🎨 Frontend Plan (Next.js)

No UI for this feature — it is pure infrastructure.
However, create the project scaffold now:

- [ ] `npx create-next-app@latest frontend --typescript --tailwind --app`
- [ ] Install: `axios`, `clsx`, `tailwind-merge`, `react-hot-toast`
- [ ] Create `src/lib/cn.ts` (Tailwind merge utility)
- [ ] Create `src/types/api.ts` — APIResponse envelope types
- [ ] Create `src/services/api.ts` — Axios instance with base URL from env
- [ ] Create `.env.local` with `NEXT_PUBLIC_API_URL=http://localhost:8000`

---

## 4. 🔄 Integration Flow

```
alembic upgrade head
      ↓
Tables exist in PostgreSQL
      ↓
FastAPI starts → create_async_engine connects
      ↓
Route receives request → Depends(get_transaction_repo) creates repo
      ↓
Repo executes query via AsyncSession
      ↓
Returns typed result to route → serialized by Pydantic schema
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Hardcoding DATABASE_URL** — always read from `settings` (pydantic-settings), never inline strings
2. **Importing concrete repos in routes** — always inject via `Depends()` so you can swap implementations in tests
3. **Forgetting `expire_on_commit=False`** in `async_sessionmaker` — without this, accessing ORM attributes after `commit()` raises `DetachedInstanceError`
4. **Not setting `pool_size`** — default pool is too small for concurrent requests; set `pool_size=10, max_overflow=20`
5. **Missing indexes** — autogenerate does NOT add indexes automatically; add them manually in the migration file
6. **Using `WidthType.PERCENTAGE` in alembic** — this is a docx concern, but analogously: never use relative sizing in DB schemas; always use explicit types

---

## 6. ✅ Definition of Done

- [ ] `docker compose up postgres -d` starts cleanly
- [ ] `alembic upgrade head` applies without errors
- [ ] All 6 tables exist with correct columns verified via `\d tablename`
- [ ] All indexes applied and verified
- [ ] `alembic downgrade -1` reverses cleanly
- [ ] `get_db()` dependency yields a session and closes it on exit (test with a basic route)
- [ ] Concrete repos implement all methods from their interface (no `NotImplementedError`)
- [ ] `.env` is gitignored, `.env.example` is committed
- [ ] `tsc --noEmit` passes on frontend scaffold
