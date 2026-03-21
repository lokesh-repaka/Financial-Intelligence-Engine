# F9 — Model Insights Panel
# F10 — Reporting System (Daily/Weekly/Impact)
# F11 — Materiality Filter

> **Priority:** P1
> **Depends on:** F8 (anomalies populated), F6/F7 (agent data)
> **Blocks:** F16 (export builds on reports)

---

# ═══════════════════════════════════════════════════
# F9 — MODEL INSIGHTS PANEL ✅
# ═══════════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Give finance teams transparency into how the detection system is performing.
Show model-level metrics, which signals contribute most to anomalies, and how
scores are distributed across the dataset.

**Input:** Aggregated queries against `anomalies` and `agent_logs` tables
**Output:** Metrics cards, signal contribution chart, score histogram, model agreement stats

---

## 2. 🧩 Backend Plan (FastAPI)

### Endpoints

#### `GET /api/v1/insights/metrics`

**Response:**
```python
class InsightsMetrics(BaseModel):
    total_processed: int
    total_anomalies: int          # hybrid_score >= 40
    anomaly_rate_pct: float       # total_anomalies / total_processed * 100
    avg_hybrid_score: float
    high_confidence_count: int    # confidence >= 0.67 (2/3 tools agree)
    avg_confidence: float
    low_confidence_count: int     # confidence <= 0.33 (only 1 tool agrees)
```

#### `GET /api/v1/insights/signal-contribution`

**Response:**
```python
class SignalContribution(BaseModel):
    rule_avg_score: float
    stat_avg_score: float
    ml_avg_score: float
    rule_pct: float        # rule_avg / (rule + stat + ml) * 100
    stat_pct: float
    ml_pct: float
    rule_anomaly_rate: float   # % of txns where rule_score > 0.3
    stat_anomaly_rate: float
    ml_anomaly_rate: float
```

SQL logic:
```sql
SELECT
    AVG(rule_score) as rule_avg,
    AVG(stat_score) as stat_avg,
    AVG(ml_score)   as ml_avg,
    AVG(CASE WHEN rule_score > 30 THEN 1.0 ELSE 0.0 END) as rule_anomaly_rate
FROM anomalies
WHERE created_at >= :date_from
```

#### `GET /api/v1/insights/score-distribution`

Same as `GET /api/v1/dashboard/risk-distribution` — reuse that service method.
Optionally add `model` query param to show distribution per tool:
`?model=rule` returns histogram of `rule_score` values instead of `hybrid_score`.

---

## 3. 🎨 Frontend Plan (Next.js)

**Page:** `src/app/insights/page.tsx`

**Components:**
```
src/components/insights/MetricsCards.tsx
src/components/insights/SignalContributionChart.tsx
src/components/insights/ScoreHistogram.tsx
src/components/insights/ModelAgreementCard.tsx
```

### Layout

```
┌────────────────────────────────────────────────────┐
│ [Processed: 1500] [Anomalies: 75] [Rate: 5%]       │
│ [Avg Score: 34.2] [High Conf: 48] [Low Conf: 12]   │
│────────────────────────────────────────────────────│
│ Signal Contribution (Donut Chart)                  │
│   Rule: 42% | Stat: 31% | ML: 27%                 │
│────────────────────────────────────────────────────│
│ Score Distribution (Bar Chart)                     │
│   Green bars (0–39) | Amber (40–69) | Red (70–100) │
│────────────────────────────────────────────────────│
│ Model Agreement                                    │
│   All 3 agree (High): 48 anomalies — most reliable │
│   2 of 3 agree (Medium): 27 anomalies             │
│   Only 1 flagged (Low): 12 — review manually       │
└────────────────────────────────────────────────────┘
```

### `SignalContributionChart`
Use Recharts `<PieChart>` (donut) with 3 slices: Rule, Stat, ML.
Label each slice with percentage and average score.

### `ModelAgreementCard`
Static table showing 3 rows (all agree / 2 agree / 1 agrees) with counts and
a recommendation (e.g., "Prioritize review of all-3-agree anomalies first").

---

## 4. 🔄 Integration Flow

```
User opens Insights page
      ↓
3 parallel API calls: /insights/metrics + /insights/signal-contribution + /insights/score-distribution
      ↓
MetricsCards + SignalContributionChart + ScoreHistogram render
      ↓
User sees: which engine contributes most, overall anomaly rate, score spread
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Showing signal contribution as raw score averages** — normalize to percentages; a rule avg of 35 and stat avg of 28 means nothing without the ratio
2. **Not filtering by `confidence`** — low-confidence anomalies (1 tool agrees) should be visually distinct so users know to treat them as hints, not certainties
3. **Fetching full anomaly rows for aggregation** — use SQL aggregates server-side; never ship 10k rows to the frontend to aggregate in JavaScript

---

## 6. ✅ Definition of Done (F9)

- [ ] All 3 insight endpoints return correct aggregated data
- [ ] `SignalContributionChart` percentages sum to 100%
- [ ] `ModelAgreementCard` counts match: all-agree + 2-agree + 1-agree = total anomalies
- [ ] Page loads in < 1 second (aggregation queries, not row-level)


---
---


# ═══════════════════════════════════════════════════
# F10 — REPORTING SYSTEM ✅
# ═══════════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Generate structured reports summarizing anomaly patterns over time. Three report types:
daily snapshot, weekly trend analysis, and financial impact summary.

**Input:** Date range + tenant ID
**Output:** Structured report data stored in `reports` table + viewable in UI

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — Report Service (`services/report_service.py`)

**`generate_daily_report(tenant_id, date) -> DailyReport`**

Queries for a single calendar day:
```python
class DailyReport(BaseModel):
    report_date: date
    total_transactions: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    total_risk_amount: Decimal
    top_risky_users: list[dict]    # top 5 by avg score
    top_risky_vendors: list[dict]  # top 5 by avg score
    new_anomaly_patterns: list[str]  # LLM-generated (optional)
```

**`generate_weekly_report(tenant_id, week_start) -> WeeklyReport`**

```python
class WeeklyReport(BaseModel):
    week_start: date
    week_end: date
    daily_breakdown: list[DailyReport]   # 7 DailyReport objects
    week_over_week_change: float          # % change vs previous week
    repeated_offenders: list[dict]        # users with anomalies in 3+ days
    highest_risk_day: date
    total_amount_at_risk: Decimal
```

**`generate_impact_report(tenant_id, date_from, date_to) -> ImpactReport`**

```python
class ImpactReport(BaseModel):
    period_start: date
    period_end: date
    total_transactions: int
    total_amount_processed: Decimal
    total_amount_at_risk: Decimal        # sum of amounts for High+Medium anomalies
    risk_percentage: float               # at_risk / total * 100
    breakdown_by_type: dict              # by transaction_type field
    top_10_anomalies: list[AnomalyListItem]  # highest scored
```

### Step 2 — Persist Reports

After generating each report, upsert into `reports` table so they can be retrieved
without re-computing. Include `report_type` = `"daily"`, `"weekly"`, or `"impact"`.

### Step 3 — Endpoints

```
GET /api/v1/reports/daily?date=2026-03-18
GET /api/v1/reports/weekly?week_start=2026-03-16
GET /api/v1/reports/impact?date_from=2026-03-01&date_to=2026-03-18
```

Each endpoint:
1. Check if cached report exists in `reports` table for this date range
2. If exists: return cached
3. If not: generate, persist, return

---

## 3. 🎨 Frontend Plan (Next.js)

**Page:** `src/app/reports/page.tsx`

**Components:**
```
src/components/reports/ReportTypeSelector.tsx   # Tab: Daily | Weekly | Impact
src/components/reports/DailyReportView.tsx
src/components/reports/WeeklyReportView.tsx
src/components/reports/ImpactReportView.tsx
```

### `ReportTypeSelector` — Tabs

Three tabs at the top. Each tab shows a date picker and "Generate Report" button.
The currently selected report renders below.

### `DailyReportView`

- Summary row: 4 stat pills (total, high, medium, low)
- Two side-by-side tables: "Top Risky Users" and "Top Risky Vendors" (top 5 each)

### `WeeklyReportView`

- Recharts `<BarChart>` with 7 bars (Mon–Sun), stacked by risk level
- Summary table: week-over-week % change (green if improved, red if worsened)
- "Repeated Offenders" table: users flagged on 3+ days

### `ImpactReportView`

- Large stat card: "Total Amount at Risk: $X,XXX,XXX (Y%)"
- Donut chart: amount by transaction type
- Sortable table of top 10 highest-scoring anomalies

---

## 4. 🔄 Integration Flow

```
User selects "Daily" tab, picks date 2026-03-18
      ↓
GET /api/v1/reports/daily?date=2026-03-18
      ↓
report_service checks cache → generates if missing
      ↓
DailyReportView renders with risk counts + top risky tables
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Re-generating reports on every request** — always check and use the cache first
2. **Not handling timezone for `report_date`** — "March 18" means different things in UTC vs IST; always compute date boundaries in UTC
3. **Calculating `week_start` incorrectly** — Monday = start of week (ISO standard), not Sunday

---

## 6. ✅ Definition of Done (F10)

- [ ] All 3 report endpoints return data without errors
- [ ] Second call to same report uses cached data (verify via response time: < 50ms)
- [ ] `week_over_week_change` is correct: positive = more anomalies (bad), negative = fewer (good)
- [ ] `total_amount_at_risk` only includes High + Medium anomalies (not Low)
- [ ] All 3 report views render in the UI


---
---


# ═══════════════════════════════════════════════════
# F11 — MATERIALITY FILTER ✅
# ═══════════════════════════════════════════════════

> **Status:** ✅ Done

## 1. 🎯 Feature Goal

Allow finance teams to configure a minimum amount threshold below which anomalies are
suppressed — even if technically flagged. A $5 anomaly is rarely worth investigating.

**Input:** Configurable `materiality_threshold` (amount in currency)
**Output:** Anomalies with `transaction.amount < threshold` are marked `is_flagged=False`
and excluded from dashboard counts

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — Configuration Endpoints

```
GET  /api/v1/config/thresholds
PUT  /api/v1/config/thresholds
```

**GET Response:**
```json
{
  "materiality_threshold": 500.00,
  "risk_weights": { "rule": 0.4, "stat": 0.3, "ml": 0.3 },
  "risk_levels": { "high_min": 70, "medium_min": 40 }
}
```

**PUT Request body:** Any subset of the above (partial update).

Store configuration in a `tenant_config` table (one row per tenant):
| Column | Type | Default |
|--------|------|---------|
| `tenant_id` | UUID | PK |
| `materiality_threshold` | Numeric | 500.00 |
| `rule_weight` | Numeric | 0.4 |
| `stat_weight` | Numeric | 0.3 |
| `ml_weight` | Numeric | 0.3 |
| `high_score_min` | Integer | 70 |
| `medium_score_min` | Integer | 40 |

### Step 2 — Apply Materiality Filter

In `InvestigatorAgent._persist_anomaly()`, after computing `hybrid_score`:
```python
config = await config_repo.get_by_tenant(tenant_id)
if transaction.amount < config.materiality_threshold:
    is_flagged = False   # suppress — below materiality
    risk_level = "Low"   # override to Low regardless of score
```

### Step 3 — Filter from Dashboard Queries

In `DashboardService` and `AnomalyRepo.list_paginated()`:
- Add `is_flagged=True` filter to all count queries by default
- Add optional `include_below_materiality: bool = False` parameter to anomaly list

---

## 3. 🎨 Frontend Plan (Next.js)

**Page/Section:** Add a Settings panel to the existing layout.

**File:** `src/app/settings/page.tsx`

UI:
```
Materiality Threshold:  [ $   500.00 ]
Risk Weights:           Rule [ 0.4 ] Stat [ 0.3 ] ML [ 0.3 ]
Risk Level Thresholds:  High ≥ [ 70 ] Medium ≥ [ 40 ]
                        [ Save Settings ]
```

Validation:
- `materiality_threshold` must be ≥ 0
- Weights must sum to 1.0 (show running total: "0.7 / 1.0 — add 0.3 more")
- `high_score_min > medium_score_min` (High threshold must be stricter)

Add a small settings gear icon in the sidebar that links to `/settings`.

---

## 4. 🔄 Integration Flow

```
User sets materiality_threshold = $1,000
      ↓
PUT /api/v1/config/thresholds → saved to tenant_config
      ↓
Next pipeline run: InvestigatorAgent checks threshold
      ↓
Transaction with amount=$450 → is_flagged=False, risk_level overridden to Low
      ↓
Dashboard counts exclude this transaction from High/Medium counts
      ↓
User sees only material anomalies in the table
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Applying materiality filter to risk score calculation** — filter is applied AFTER scoring; the score is still computed and stored, but `is_flagged` is set to False
2. **Not validating weight sum** — weights that don't sum to 1.0 will silently produce wrong hybrid scores; reject on PUT with a 422 error
3. **Storing config per-request in memory** — load config from DB per pipeline run, not per-transaction (one DB call per batch, not per row)

---

## 6. ✅ Definition of Done (F11)

- [ ] `GET /config/thresholds` returns current values
- [ ] `PUT /config/thresholds` saves and applies immediately
- [ ] PUT with weights not summing to 1.0 returns 422
- [ ] Transactions below materiality threshold have `is_flagged=False`
- [ ] Dashboard overview count excludes suppressed anomalies
- [ ] Settings page saves and shows confirmation toast
- [ ] Anomaly list has optional "Show suppressed" toggle
