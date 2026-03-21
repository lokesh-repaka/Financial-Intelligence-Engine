# F8 — Anomaly Dashboard (UI Overview + Drill-Down) ✅

> **Priority:** P0
> **Status:** ✅ Done
> **Depends on:** F6/F7 (anomalies table populated), F12 (DB)
> **Blocks:** F9, F10

---

## 1. 🎯 Feature Goal

Build the main dashboard — the primary screen users see after uploading and analyzing data.
Shows risk overview cards, a filterable/sortable anomaly table, and a transaction drill-down
detail view.

**Input:** Queries against `anomalies JOIN transactions` (and optionally `features`)
**Output:**
- Risk summary cards: total, high, medium, low counts + total at-risk amount
- Paginated anomaly table with risk badges and scores
- Drill-down modal or page: full anomaly detail with narrative, scores, and features

---

## 2. 🧩 Backend Plan (FastAPI)

### 2.1 — Dashboard Overview Endpoint

**URL:** `GET /api/v1/dashboard/overview`
**Query params:** `date_from` (ISO date, optional), `date_to` (ISO date, optional), `tenant_id`

**Response schema:**
```python
class DashboardOverview(BaseModel):
    total_transactions: int
    total_analyzed: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    total_at_risk_amount: Decimal
    avg_hybrid_score: float
    risk_trend: list[RiskTrendPoint]   # daily counts for chart

class RiskTrendPoint(BaseModel):
    date: str           # "2026-03-18"
    high: int
    medium: int
    low: int
```

**Service logic (`services/dashboard_service.py`):**

```sql
-- total_transactions
SELECT COUNT(*) FROM transactions WHERE tenant_id = :tenant_id
  AND date BETWEEN :date_from AND :date_to

-- risk counts
SELECT risk_level, COUNT(*), SUM(t.amount)
FROM anomalies a JOIN transactions t ON a.transaction_id = t.id
WHERE t.tenant_id = :tenant_id AND a.risk_level IN ('High','Medium','Low')
  AND t.date BETWEEN :date_from AND :date_to
GROUP BY risk_level

-- risk trend (daily)
SELECT DATE(t.date) as day, a.risk_level, COUNT(*)
FROM anomalies a JOIN transactions t ON a.transaction_id = t.id
WHERE t.tenant_id = :tenant_id AND t.date BETWEEN :date_from AND :date_to
GROUP BY day, a.risk_level
ORDER BY day
```

---

### 2.2 — Anomaly List Endpoint

**URL:** `GET /api/v1/anomalies`
**Query params:**
- `page` (default 1), `limit` (default 20, max 100)
- `risk_level` (optional: `High` | `Medium` | `Low`)
- `min_score`, `max_score` (optional: 0–100)
- `date_from`, `date_to` (optional ISO dates)
- `sort_by` (default `hybrid_score`), `order` (`asc` | `desc`)
- `tenant_id`

**Response schema:**
```python
class AnomalyListItem(BaseModel):
    id: UUID
    transaction_id: UUID
    amount: Decimal
    date: datetime
    user_id: str
    vendor_id: str
    hybrid_score: float
    risk_level: str
    rule_score: float
    stat_score: float
    ml_score: float
    confidence: float
    is_flagged: bool
```

Use `PaginatedResponse[AnomalyListItem]` envelope.

**Service logic:** Single JOIN query with dynamic `WHERE` and `ORDER BY` clauses.
Build the query conditionally — do NOT concatenate SQL strings; use SQLAlchemy `and_()`.

---

### 2.3 — Anomaly Detail Endpoint

**URL:** `GET /api/v1/anomalies/{anomaly_id}`

**Response schema:**
```python
class AnomalyDetail(BaseModel):
    anomaly: AnomalyListItem
    transaction: TransactionResponse
    features: FeatureRecord
    agent_narrative: str
    tools_used: list[str]
    agent_thoughts: list[AgentLogItem]   # thought trace from agent_logs
```

**Service logic:**
1. Load anomaly by ID
2. Load transaction by `anomaly.transaction_id`
3. Load features by `anomaly.transaction_id`
4. Load agent logs by `transaction_id`, ordered by `created_at`
5. Return combined `AnomalyDetail`

---

### 2.4 — Top Risky Users/Accounts Endpoint

**URL:** `GET /api/v1/dashboard/top-risky`
**Query params:** `by` (`user_id` | `vendor_id`), `limit` (default 10)

**Response:**
```python
class TopRiskyItem(BaseModel):
    entity_id: str           # user_id or vendor_id
    transaction_count: int
    avg_score: float
    total_amount: Decimal
    high_risk_count: int
```

**Query:** GROUP BY user_id/vendor_id with aggregations, ORDER BY avg_score DESC.

---

### 2.5 — Risk Distribution Endpoint

**URL:** `GET /api/v1/dashboard/risk-distribution`

**Response:**
```python
class RiskDistribution(BaseModel):
    histogram: list[HistogramBucket]
    percentiles: dict[str, float]   # {"p50": 32.1, "p90": 71.4, "p99": 94.0}

class HistogramBucket(BaseModel):
    range_start: int    # e.g. 0
    range_end: int      # e.g. 10
    count: int
```

Compute using SQL `WIDTH_BUCKET(hybrid_score, 0, 100, 10)` for 10 equal buckets.

---

## 3. 🎨 Frontend Plan (Next.js)

### Files to Create

```
src/app/dashboard/page.tsx
src/app/anomalies/page.tsx
src/app/anomalies/[id]/page.tsx
src/components/dashboard/RiskOverviewCards.tsx
src/components/dashboard/RiskTrendChart.tsx
src/components/dashboard/RiskDistributionChart.tsx
src/components/dashboard/TopRiskyTable.tsx
src/components/anomalies/AnomalyTable.tsx
src/components/anomalies/AnomalyFilters.tsx
src/components/anomalies/AnomalyDetailView.tsx
src/components/anomalies/AgentThoughtTrail.tsx
src/hooks/useDashboard.ts
src/hooks/useAnomalies.ts
src/services/dashboard.service.ts
src/services/anomaly.service.ts
```

---

### Step 1 — Dashboard Page (`src/app/dashboard/page.tsx`)

Layout (top to bottom):
1. Page header: "Risk Dashboard"
2. Date range filter (two date inputs — `date_from`, `date_to`)
3. `<RiskOverviewCards>` — 4 cards
4. Two-column row: `<RiskTrendChart>` (left, wider) | `<RiskDistributionChart>` (right)
5. `<TopRiskyTable>` — toggle between "By User" and "By Vendor"

---

### Step 2 — `RiskOverviewCards` Component

4 stat cards in a responsive grid (2×2 on mobile, 4×1 on desktop):

| Card | Value | Color |
|------|-------|-------|
| Total Transactions | N | Gray |
| 🔴 High Risk | N | Red |
| 🟡 Medium Risk | N | Amber |
| 🟢 Low Risk | N | Green |

Each card also shows: total at-risk amount in currency format under the count.

---

### Step 3 — `RiskTrendChart` Component

Use **Recharts** `<LineChart>`:
- X-axis: date (formatted `MMM DD`)
- Y-axis: count
- 3 lines: High (red), Medium (amber), Low (green)
- Tooltip on hover showing exact counts

Data from `risk_trend` array in overview response.

---

### Step 4 — `RiskDistributionChart` Component

Use **Recharts** `<BarChart>`:
- X-axis: score buckets (0–10, 10–20, ... 90–100)
- Y-axis: transaction count
- Bars colored by risk zone: green (0–39), amber (40–69), red (70–100)

---

### Step 5 — Anomaly List Page (`src/app/anomalies/page.tsx`)

Top: `<AnomalyFilters>` — inline filter bar:
- Risk level dropdown: All | High | Medium | Low
- Score range: two number inputs (0–100)
- Date range: two date inputs

Below: `<AnomalyTable>` — sortable table with columns:
```
Date | Vendor | Amount | User | Rule | Stat | ML | Risk | Score | Action
```
- `Risk` column: `<RiskBadge level="High" />`
- `Score` column: shows hybrid score as a colored number
- `Action` column: "View Details" → navigates to `/anomalies/{id}`
- Clicking column headers toggles `sort_by` and `order`

Below table: `<Pagination>` component.

---

### Step 6 — Anomaly Detail Page (`src/app/anomalies/[id]/page.tsx`)

Layout (top to bottom):
1. Back link: "← All Anomalies"
2. Transaction summary header: Date | Amount | Vendor | User
3. `<NarrativeCard>` (from F7) — the AI narrative with scores
4. Feature breakdown table — all feature values in a two-column grid
5. `<AgentThoughtTrail>` — expandable section showing the agent's reasoning steps

---

### Step 7 — `AgentThoughtTrail` Component

Shows the ReAct trace from `agent_logs`:
```
[Action]      Called rule_engine — score: 0.52, 3 rules triggered
[Observation] Large transaction ($14,200), weekend flag, month-end spike
[Action]      Called statistical_engine — score: 0.28
[Observation] z_score=2.1, deviation_ratio=4.1x
[Action]      Called isolation_forest — score: 0.48, is_anomaly=True
[Thought]     Hybrid score: 43.6 → Medium risk
[Action]      Generated narrative via LLM
```

Collapsed by default. "Show AI Reasoning" toggle to expand.

---

### Step 8 — Hooks

**`useDashboard.ts`:**
```typescript
const { overview, distribution, topRisky, isLoading } = useDashboard({ dateFrom, dateTo });
```
Fetches all 3 dashboard endpoints in parallel via `Promise.all`.

**`useAnomalies.ts`:**
```typescript
const { anomalies, total, page, setPage, setFilters, isLoading } = useAnomalies();
```
Re-fetches when filters or page change.

---

## 4. 🔄 Integration Flow

```
User opens Dashboard
      ↓
useDashboard() fires: GET /dashboard/overview + /dashboard/risk-distribution + /dashboard/top-risky
      ↓
RiskOverviewCards + Charts render with data
      ↓
User opens Anomalies page
      ↓
useAnomalies() fires: GET /anomalies?risk_level=High&page=1
      ↓
AnomalyTable renders with pagination
      ↓
User clicks "View Details" on a row
      ↓
Navigate to /anomalies/{id}
      ↓
GET /anomalies/{id} → AnomalyDetail (transaction + features + narrative + thoughts)
      ↓
NarrativeCard + AgentThoughtTrail render
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Fetching all anomalies at once for the table** — always paginate; 10k anomalies in one request will crash the browser
2. **Building dynamic SQL by string concatenation** — use SQLAlchemy `and_()` and conditional clauses; string concat is a SQL injection risk
3. **Not debouncing filter inputs** — score range inputs will fire an API call on every keystroke; use `useDebounce` (300ms) before triggering refetch
4. **Showing `null` narrative in the UI** — if `agent_narrative` is null (not yet analyzed), show "Analysis pending" placeholder, not a blank card
5. **Hardcoding date ranges** — default to "last 30 days" on dashboard load; calculate dynamically from `new Date()`, not a hardcoded string

---

## 6. ✅ Definition of Done

- [ ] `GET /api/v1/dashboard/overview` returns correct counts matching the DB
- [ ] `GET /api/v1/anomalies` paginates correctly with all filter combinations
- [ ] `GET /api/v1/anomalies/{id}` returns full detail including features and agent thoughts
- [ ] Dashboard page loads in < 2 seconds with 10k transactions in DB
- [ ] Anomaly table sorts correctly by each column
- [ ] All filter combinations produce correct results (test at least 6 combos)
- [ ] `NarrativeCard` shows correct color for each risk level
- [ ] `AgentThoughtTrail` renders all thought/action/observation logs
- [ ] Pagination works — page 2 shows different rows than page 1
- [ ] Empty state shown when no anomalies match filters (not a blank table)
