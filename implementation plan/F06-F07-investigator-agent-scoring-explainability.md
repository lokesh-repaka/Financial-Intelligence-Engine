# F6 — Hybrid Risk Scoring + F7 — Explainability Engine ✅
# (Implemented together as the Investigator Agent)

> In v3.0, F6 and F7 are not separate services — they are the **Investigator Agent's**
> reasoning and output step. The agent calls tools (F3, F4, F5), reasons over results, and
> produces both the hybrid score and the natural-language narrative in one pass.
>
> **Priority:** P0
> **Status:** ✅ Done
> **Depends on:** F19 (IAgent, ILLMClient), F3, F4, F5 (tools), F2 (features)
> **Blocks:** F8 (dashboard reads anomaly table), F9, F10

---

## 1. 🎯 Feature Goals

### F6 — Hybrid Risk Scoring
Combine rule, statistical, and ML scores into a single `hybrid_score` (0–100) and
classify it as `Low`, `Medium`, or `High` risk.

**Formula:** `hybrid_score = (0.4 × rule_score + 0.3 × stat_score + 0.3 × ml_score) × 100`

### F7 — Explainability Engine
Translate raw tool outputs (flags, z-scores, ML predictions) into a concise, plain-English
narrative that a finance analyst can read and act on.

**Example output:**
> "This $14,200 transaction from vendor XYZ was flagged as HIGH risk. It is 4.1 standard
> deviations above the user's average spend ($890) and occurred on a Saturday at 11:47 PM.
> All three detection models agree: rule-based policies, statistical analysis, and the
> ML model each independently flagged this transaction."

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — Investigator Agent (`agents/investigator_agent.py`)

**Class: `InvestigatorAgent(IAgent)`**

**Constructor:**
```python
def __init__(
    self,
    llm: ILLMClient,
    rule_tool: ITool,
    stat_tool: ITool,
    ml_tool: ITool,
    anomaly_repo: IAnomalyRepo,
    agent_log_repo: IAgentLogRepo,
):
```
All injected via DI — agent never imports concrete classes.

---

**`run(context: AgentContext) -> AgentResult`**

The agent follows a **ReAct loop**: Thought → Action → Observation → Thought → ...

Implement as a sequence of private methods:

---

#### Private Method A: `_load_features(transaction_id) -> dict`

Load the feature record from DB via repository.
If no features found: raise `ProcessingError("Features not computed for transaction")`
Convert SQLAlchemy model to dict.

---

#### Private Method B: `_execute_tools(features: dict) -> dict`

Call all three tools and collect results:
```python
rule_result  = self.rule_tool.run(features)
stat_result  = self.stat_tool.run(features)
ml_result    = self.ml_tool.run(features)

return {
    "rule":  rule_result,
    "stat":  stat_result,
    "ml":    ml_result,
}
```
Log each tool call as `AgentLog(step_type="action", content=f"Called {tool.name}")`.
Log each result as `AgentLog(step_type="observation", content=str(result.raw_output))`.

---

#### Private Method C: `_compute_hybrid_score(tool_results: dict) -> tuple[float, str]`

```python
weights = {"rule": 0.4, "stat": 0.3, "ml": 0.3}

rule_score = tool_results["rule"].score   # 0.0–1.0
stat_score = tool_results["stat"].score
ml_score   = tool_results["ml"].score

# If ML model not trained: ml_score has confidence=0.0
# Redistribute its weight proportionally
if tool_results["ml"].confidence == 0.0:
    weights = {"rule": 0.57, "stat": 0.43, "ml": 0.0}

hybrid = (
    weights["rule"] * rule_score +
    weights["stat"] * stat_score +
    weights["ml"]   * ml_score
) * 100  # Scale to 0–100

# Classify risk level
if hybrid >= 70:
    risk_level = "High"
elif hybrid >= 40:
    risk_level = "Medium"
else:
    risk_level = "Low"

return round(hybrid, 2), risk_level
```

---

#### Private Method D: `_generate_narrative(transaction, features, tool_results, hybrid_score, risk_level) -> str`

This is where the LLM turns numbers into words.

**System prompt:**
```
You are a senior financial fraud analyst. You are given structured data about a
transaction and the outputs of three anomaly detection models. Write a concise,
factual 2–3 sentence explanation for why this transaction was flagged.
- Use plain English. No technical jargon (e.g. "z-score").
- Mention: amount, comparison to user average, timing, and which models flagged it.
- Do NOT speculate about fraud. Only state what the data shows.
- Risk level: {risk_level}. Be proportionally alarmed.
```

**User prompt (build from data):**
```
Transaction: ${amount} on {date}, vendor: {vendor_id}, user: {user_id}
User's average spend: ${user_avg_amount}
Rule flags: {rule_flags}
Statistical deviation: {deviation_ratio:.1f}x above rolling average
ML model: {"flagged as anomaly" if is_ml_anomaly else "normal"}
Hybrid score: {hybrid_score}/100 ({risk_level})
```

Call `llm.complete(system_prompt, user_prompt)`.
Log result as `AgentLog(step_type="thought", content="Generated narrative")`.

---

#### Private Method E: `_persist_anomaly(transaction_id, scores, risk_level, narrative, tool_results)`

Build the anomaly dict and call `anomaly_repo.upsert()`:
```python
{
    "transaction_id": transaction_id,
    "rule_score": round(tool_results["rule"].score * 100, 2),
    "stat_score": round(tool_results["stat"].score * 100, 2),
    "ml_score":   round(tool_results["ml"].score * 100, 2),
    "hybrid_score": hybrid_score,
    "risk_level": risk_level,
    "agent_narrative": narrative,
    "confidence": compute_confidence(tool_results),
    "tools_used": ["rule_engine", "statistical_engine", "isolation_forest"],
    "is_flagged": risk_level in ("Medium", "High"),
}
```

**`compute_confidence(tool_results) -> float`:**
Confidence = proportion of tools that agree on `is_anomaly`:
```python
votes = [r.is_anomaly for r in tool_results.values()]
confidence = sum(votes) / len(votes)   # 0.0, 0.33, 0.67, or 1.0
```

---

#### Main `run()` Orchestration

```python
async def run(self, context: AgentContext) -> AgentResult:
    thoughts = []
    try:
        features     = await self._load_features(context.transaction_id)
        thoughts.append(f"Loaded {len(features)} features")

        tool_results = self._execute_tools(features)
        thoughts.append(f"Rule: {tool_results['rule'].score:.2f}, "
                        f"Stat: {tool_results['stat'].score:.2f}, "
                        f"ML: {tool_results['ml'].score:.2f}")

        hybrid, risk = self._compute_hybrid_score(tool_results)
        thoughts.append(f"Hybrid score: {hybrid}/100 → {risk}")

        narrative    = await self._generate_narrative(...)
        thoughts.append("Narrative generated")

        await self._persist_anomaly(...)
        return AgentResult(success=True, output={"hybrid_score": hybrid}, thoughts=thoughts)

    except Exception as e:
        return AgentResult(success=False, output={}, thoughts=thoughts, error=str(e))
```

---

### Step 2 — Pipeline Orchestration Route

The Investigator Agent is called for **each transaction** in a batch.
Add to `api/v1/pipeline.py`:

```
POST /api/v1/pipeline/analyze
Body: { "tenant_id": "uuid", "transaction_ids": ["uuid", ...] | null }
```

If `transaction_ids` is null: process ALL unanalyzed transactions for the tenant.

Implementation:
1. Load transaction IDs from DB
2. For each ID, build `AgentContext` and call `investigator_agent.run()`
3. Run in batches of 50 to avoid overwhelming the LLM API
4. Use `asyncio.gather()` within each batch for concurrent execution
5. Return `{ "analyzed": N, "high": N, "medium": N, "low": N, "errors": N }`

**LLM cost warning:** Each narrative call costs ~0.001–0.005 USD. For 1000 transactions,
this is $1–5. Add a `dry_run: bool` option that skips LLM calls and returns scores only.

---

### Step 3 — DI Wiring (`api/dependencies.py`)

```python
def get_investigator_agent(
    llm=Depends(get_llm_client),
    rule=Depends(get_rule_engine),
    stat=Depends(get_stat_engine),
    ml=Depends(get_isolation_forest),
    anomaly_repo=Depends(get_anomaly_repo),
    log_repo=Depends(get_agent_log_repo),
) -> InvestigatorAgent:
    return InvestigatorAgent(llm, rule, stat, ml, anomaly_repo, log_repo)
```

---

## 3. 🎨 Frontend Plan (Next.js)

### `NarrativeCard` Component (`src/components/anomalies/NarrativeCard.tsx`)

The star UI element for this feature. Shown on the anomaly detail page.

Props:
```typescript
interface NarrativeCardProps {
  narrative: string;
  riskLevel: 'Low' | 'Medium' | 'High';
  confidence: number;
  toolsUsed: string[];
  ruleScore: number;
  statScore: number;
  mlScore: number;
  hybridScore: number;
}
```

Layout:
```
┌─────────────────────────────────────────────────────────┐
│  🔴 HIGH RISK — 82/100 confidence: 100%                 │
│─────────────────────────────────────────────────────────│
│  This $14,200 transaction from vendor XYZ was flagged   │
│  as high risk. It is 4.1x above the user's rolling      │
│  average and all three detection models agreed.         │
│─────────────────────────────────────────────────────────│
│  Rule Score  ████████░░  52     Tools: ✓ Rule ✓ Stat ✓ ML │
│  Stat Score  █████░░░░░  31                              │
│  ML Score    ████████░░  48                              │
└─────────────────────────────────────────────────────────┘
```

Color coding:
- `High` → red border and badge
- `Medium` → amber border and badge
- `Low` → green border and badge

### `RiskBadge` Component (`src/components/anomalies/RiskBadge.tsx`)

Reusable badge: `<RiskBadge level="High" />` → renders colored pill.
Used in both the anomaly table and the NarrativeCard.

---

## 4. 🔄 Integration Flow

```
POST /api/v1/pipeline/analyze
      ↓
InvestigatorAgent.run() for each transaction
      ↓
  [Thought] Load features from DB
  [Action] Call rule_engine_tool.run() → ToolResult
  [Action] Call stat_engine_tool.run() → ToolResult
  [Action] Call isolation_forest_tool.run() → ToolResult
  [Observation] rule=0.52, stat=0.28, ml=0.48
  [Thought] Compute hybrid: 0.4×0.52 + 0.3×0.28 + 0.3×0.48 = 0.436 → 43.6 → Medium
  [Action] Call LLM with context → narrative text
      ↓
anomaly_repo.upsert() → anomalies table updated
agent_log_repo.append_log() → reasoning trace stored
      ↓
Dashboard (F8) reads from anomalies table
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Calling the LLM for every transaction individually in a loop** — use `asyncio.gather()` with a batch size limit; serial LLM calls on 1000 transactions will take 30+ minutes
2. **Not handling the case when ML model is not trained** — the weight redistribution logic in `_compute_hybrid_score` is essential; do not skip it
3. **Letting the LLM produce speculation in narratives** — the system prompt must explicitly forbid speculation; validate output doesn't contain words like "fraud", "criminal", "likely"
4. **Not storing the agent thought trace** — without `agent_logs`, you cannot debug why the agent gave a specific score; always persist thoughts
5. **Using `0–100` scores inside the agent** — keep everything `0.0–1.0` internally; only multiply by 100 for the final `hybrid_score` stored in DB

---

## 6. ✅ Definition of Done

- [ ] `POST /api/v1/pipeline/analyze` processes 100 transactions without error
- [ ] Every analyzed transaction has a row in `anomalies` table
- [ ] Every anomaly has a non-empty `agent_narrative`
- [ ] `hybrid_score` formula verified: 0.4×rule + 0.3×stat + 0.3×ml
- [ ] Risk level thresholds: High ≥ 70, Medium 40–69, Low < 40
- [ ] `confidence` reflects tool agreement (0.0, 0.33, 0.67, or 1.0)
- [ ] `agent_logs` table contains thought/action/observation rows per transaction
- [ ] `NarrativeCard` renders with correct colors per risk level
- [ ] `dry_run=true` runs without LLM calls and returns scores only
- [ ] Narrative does NOT contain speculative fraud language
