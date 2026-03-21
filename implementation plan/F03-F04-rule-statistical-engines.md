# F3 — Rule-Based Engine (Known Anomaly Detection) ✅
# F4 — Statistical Engine (Z-Score / Deviation Detection) ✅

> These two engines are built together — they are both "tools" in the agentic architecture,
> both lightweight, and both follow the `ITool` interface from F19.
>
> **Priority:** P0
> **Status:** ✅ Done
> **Depends on:** F12, F19 (ITool interface), F2 (features computed)
> **Blocks:** F6 (hybrid scoring)

---

## 1. 🎯 Feature Goals

### F3 — Rule-Based Engine
Detect anomalies based on known, hard-coded policy rules. Fast, interpretable, no ML needed.

**Input:** A single transaction's features (`FeatureRecord`)
**Output:** `ToolResult` with `score`, `is_anomaly`, and list of triggered rule names

### F4 — Statistical Engine
Detect anomalies by measuring how statistically unusual an amount is for a given user.

**Input:** A single transaction's features (`FeatureRecord`)
**Output:** `ToolResult` with `score` based on z-score and deviation ratio

---

## 2. 🧩 Backend Plan (FastAPI)

Both engines are implemented as **Tools** (implement `ITool`). They are NOT exposed
as standalone API endpoints. They are called by the `InvestigatorAgent` (F7).

---

### F3: Rule-Based Engine

#### File: `tools/data_tools/rule_engine.py`

**Class: `RuleEngineTool(ITool)`**
```
name = "rule_engine"
description = "Checks transactions against known policy rules. Returns a score
               and list of violated rules."
```

**Step 1 — Define Configurable Thresholds**

Store in `config.py` (can be overridden per tenant later):
```python
LARGE_TXN_THRESHOLD: float = 10_000.0      # Flag amounts above this
WEEKEND_FLAG: bool = True                  # Flag weekend transactions
MONTH_END_FLAG: bool = True                # Flag month-end transactions
FREQ_SPIKE_RATIO: float = 3.0             # Flag if freq_ratio > 3x baseline
HIGH_FREQ_24H: int = 10                    # Flag if >10 transactions in 24h
```

**Step 2 — Implement `run(input_data: dict) -> ToolResult`**

`input_data` is the feature dict. Apply each rule and collect flags:

```
Rule 1 — Large Transaction:
  IF amount > LARGE_TXN_THRESHOLD:
    add flag "Large transaction: ${amount} exceeds ${threshold}"
    add score_contribution = 40

Rule 2 — Weekend Transaction:
  IF is_weekend AND WEEKEND_FLAG:
    add flag "Transaction on weekend ({day_name})"
    add score_contribution = 15

Rule 3 — Month-End Spike:
  IF is_month_end AND deviation_ratio > 2.0:
    add flag "Month-end transaction is {deviation_ratio:.1f}x above rolling avg"
    add score_contribution = 25

Rule 4 — High Frequency:
  IF txn_count_last_24h > HIGH_FREQ_24H:
    add flag "User made {count} transactions in last 24h (threshold: {HIGH_FREQ_24H})"
    add score_contribution = 35

Rule 5 — Frequency Spike:
  IF freq_ratio > FREQ_SPIKE_RATIO:
    add flag "Transaction frequency is {freq_ratio:.1f}x above user baseline"
    add score_contribution = 30
```

**Step 3 — Compute Final Score**

```python
raw_score = sum(contributions)          # Can exceed 100
normalized_score = min(raw_score, 100) / 100  # Normalize to 0.0–1.0
is_anomaly = normalized_score > 0.3     # Configurable threshold
```

Return `ToolResult(score=normalized_score, is_anomaly=is_anomaly,
                   raw_output={"flags": flag_list, "rules_triggered": len(flags)})`

**Step 4 — Register as Singleton in DI**

In `api/dependencies.py`:
```python
def get_rule_engine() -> ITool:
    return RuleEngineTool()   # Stateless — safe as singleton
```

---

### F4: Statistical Engine

#### File: `tools/data_tools/stat_engine.py`

**Class: `StatisticalEngineTool(ITool)`**
```
name = "statistical_engine"
description = "Scores a transaction based on how statistically unusual it is
               for the user (z-score and rolling average deviation)."
```

**Step 1 — Define Thresholds** (in `config.py`):
```python
ZSCORE_MEDIUM_THRESHOLD: float = 2.0   # Above this = medium anomaly signal
ZSCORE_HIGH_THRESHOLD: float = 3.0     # Above this = strong anomaly signal
DEVIATION_RATIO_THRESHOLD: float = 2.5 # Amount is 2.5x rolling avg = flag
```

**Step 2 — Implement `run(input_data: dict) -> ToolResult`**

Score contributions:
```
Z-Score component:
  IF z_score is None:
    zscore_contrib = 0.0   (not enough history)
  ELIF abs(z_score) >= ZSCORE_HIGH_THRESHOLD:
    zscore_contrib = 0.6   (strong signal)
  ELIF abs(z_score) >= ZSCORE_MEDIUM_THRESHOLD:
    zscore_contrib = 0.3   (medium signal)
  ELSE:
    zscore_contrib = 0.0

Deviation Ratio component:
  IF deviation_ratio is None or deviation_ratio <= 1.0:
    deviation_contrib = 0.0
  ELIF deviation_ratio >= 4.0:
    deviation_contrib = 0.5
  ELIF deviation_ratio >= DEVIATION_RATIO_THRESHOLD:
    deviation_contrib = 0.3
  ELSE:
    deviation_contrib = 0.1

Combined:
  raw = (zscore_contrib * 0.6) + (deviation_contrib * 0.4)
  score = min(raw, 1.0)
  is_anomaly = score > 0.35
```

Return `ToolResult(score=score, is_anomaly=is_anomaly, raw_output={
    "z_score": z_score, "deviation_ratio": deviation_ratio,
    "zscore_contrib": zscore_contrib, "deviation_contrib": deviation_contrib
})`

---

### Step 3 — Unit Test Both Engines (`tests/test_engines.py`)

Write a test for each rule and each threshold boundary. Examples:

```
test_rule_large_txn_above_threshold → is_anomaly=True, flag contains "Large"
test_rule_large_txn_below_threshold → is_anomaly=False
test_rule_weekend_flag              → is_anomaly=True when is_weekend=True
test_stat_high_zscore               → score ≥ 0.5 when z_score=4.0
test_stat_no_history                → score=0.0 when z_score=None
test_stat_normal_amount             → is_anomaly=False when z_score=0.5
```

---

## 3. 🎨 Frontend Plan (Next.js)

No direct UI for F3/F4 — the scores they produce appear in the Anomaly Detail page (F8).

One UI element to prepare now: `<ScoreBar>` component.

**File:** `src/components/anomalies/ScoreBar.tsx`

Props:
```typescript
interface ScoreBarProps {
  label: string;       // "Rule Score" | "Statistical Score" | "ML Score"
  score: number;       // 0–100 (will multiply by 100 when displaying)
  color: string;       // Tailwind color class
}
```

Renders a labeled horizontal progress bar:
```
Rule Score    ████████░░░░░░░  52/100
Stat Score    ████░░░░░░░░░░░  28/100
```

This component is used in F8 (Anomaly Detail) and F9 (Insights Panel).

---

## 4. 🔄 Integration Flow

```
InvestigatorAgent receives a transaction (F7)
      ↓
Agent calls: rule_engine_tool.run(feature_dict)
      ↓
RuleEngineTool applies 5 rules → ToolResult(score=0.52, flags=[...])
      ↓
Agent calls: stat_engine_tool.run(feature_dict)
      ↓
StatisticalEngineTool applies z-score + deviation → ToolResult(score=0.28)
      ↓
Both ToolResults returned to agent for hybrid scoring (F6)
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Hardcoding thresholds inside `run()`** — always pull from `settings`/config so they're tunable without code changes
2. **Returning scores > 1.0** — always clamp with `min(score, 1.0)` before returning `ToolResult`
3. **Raising exceptions on None features** — if `z_score` is `None`, return `score=0.0`, do NOT crash; missing features are expected for new users
4. **Making engines stateful** — both engines must be stateless (no instance variables that change per call) so they're safe as singletons
5. **Conflating `score` (0.0–1.0) with percentage (0–100)** — internally everything is 0.0–1.0; only multiply by 100 for display in the UI

---

## 6. ✅ Definition of Done (F3 + F4 Combined)

### F3 — Rule-Based Engine
- [ ] All 5 rules implemented and return correct flags
- [ ] Score is clamped to 0.0–1.0
- [ ] All threshold values come from `settings`, not hardcoded
- [ ] `z_score=None` input doesn't crash the engine
- [ ] Unit tests cover every rule and boundary condition

### F4 — Statistical Engine
- [ ] `z_score=4.0` returns `is_anomaly=True`
- [ ] `z_score=0.5` returns `is_anomaly=False`
- [ ] `deviation_ratio=None` returns `score=0.0`
- [ ] Both z-score and deviation components contribute independently
- [ ] Unit tests cover high/medium/normal/no-history scenarios

### Both Engines
- [ ] Both implement `ITool` fully (no `NotImplementedError` remaining)
- [ ] Registered in DI container and injectable via `Depends()`
- [ ] `ScoreBar` component renders correctly for scores 0–100
