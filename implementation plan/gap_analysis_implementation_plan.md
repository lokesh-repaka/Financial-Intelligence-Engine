# 🔍 Gap Analysis & Implementation Plan
## Financial Intelligence Engine vs. Project Description Requirements

> **Date:** 2026-03-25  
> **Status:** Analysis Complete  
> **Scope:** Comparing existing codebase against the billing analytics platform requirements

---

## Executive Summary

After a thorough analysis of the existing codebase, **6 major feature gaps** and **4 minor gaps** have been identified. The existing system has a strong foundation (FastAPI, SOLID architecture, multi-tenant design, hybrid scoring, real-time dashboards) but is missing several critical components required by the project description.

---

## ✅ What Already Exists (No Action Needed)

| Requirement | Current Implementation | Status |
|---|---|---|
| Isolation Forest (Outlier Detection) | [isolation_forest.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/tools/ml_tools/isolation_forest.py) — scikit-learn based | ✅ Complete |
| Autoencoder (Novelty Detection) | [autoencoder.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/tools/ml_tools/autoencoder.py) — PyTorch based | ✅ Complete |
| Rule-Based Checks | [rule_engine.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/tools/data_tools/rule_engine.py) — large txn, weekend, freq | ✅ Partial (see Gap 2) |
| Feature Engineering Pipeline | [feature_pipeline.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/services/feature_pipeline.py) — z-score, rolling avg, freq | ✅ Complete |
| FastAPI Backend | Full API layer with auth, DI, multi-tenant | ✅ Complete |
| NLP Query (Basic) | [sql_copilot_agent.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/agents/sql_copilot_agent.py) — intent + Text-to-SQL | ✅ Partial (see Gap 5) |
| pgvector Column | [transaction.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/domain/models/transaction.py) — `embedding` col exists | ✅ Scaffolded |
| Embeddings (OpenAI) | [openai_client.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/infrastructure/llm/openai_client.py) — `embed()` method | ✅ Complete |
| Hybrid Risk Scoring | [investigator_agent.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/agents/investigator_agent.py#L243-293) — weighted formula | ✅ Exists (see Gap 4) |
| Explainability / Narratives | LLM-powered in investigator agent | ✅ Complete |
| Next.js Dashboard + WebSocket | Full frontend with anomaly detail, copilot, insights | ✅ Complete |
| Multi-Tenant + Auth | JWT + tenant isolation | ✅ Complete |
| Celery Workers | [worker.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/worker.py) | ✅ Complete |
| CSV Export | [anomalies.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/api/v1/anomalies.py#L23-53) | ✅ Complete |

---

## 🚨 Major Feature Gaps

### GAP 1: Prophet Time-Series Trend Detection (🔴 Missing Entirely)

**Requirement:** *"Trend Detection: Time-series anomaly detection using Prophet"*

**Current State:** The system uses an LSTM forecaster for time-series analysis, but the project **specifically requires Facebook Prophet**. Prophet is better suited for billing data with strong seasonality (monthly billing cycles, quarterly patterns) and is easier to interpret.

**Why It Matters:** Prophet is explicitly listed as a required skill and model. The client expects Prophet-based trend detection, not LSTM.

#### Implementation Plan

**Files to Create:**
- `backend/app/tools/ml_tools/prophet_trend.py` — Prophet-based trend analysis tool
- `backend/ml_training/train_prophet.py` — Training/fitting script for Prophet models

**Files to Modify:**
- `backend/requirements.txt` — Add `prophet>=1.1.5`
- `backend/app/api/dependencies.py` — Register Prophet tool in DI container
- `backend/app/agents/investigator_agent.py` — Add `prophet_tool` as a 6th tool
- `backend/app/worker.py` — Wire Prophet tool into pipeline

**Detailed Steps:**

1. **Create `ProphetTrendTool`** implementing `ITool`:
   ```python
   class ProphetTrendTool(ITool):
       """
       Uses Facebook Prophet to detect trend anomalies.
       
       Logic:
       1. Fetch user's historical transactions (ds, y format)
       2. Fit Prophet model with yearly_seasonality=False, 
          weekly_seasonality=True, daily_seasonality=False
       3. Predict expected value for the current transaction date
       4. Compare actual vs predicted (yhat, yhat_lower, yhat_upper)
       5. Score: If actual falls outside prediction interval → anomaly
       """
       
       @property
       def name(self) -> str:
           return "prophet_trend"
       
       async def run(self, input_data: Dict[str, Any]) -> ToolResult:
           # Fetch history → fit Prophet → predict → compare
   ```

2. **Key Design Decisions:**
   - Prophet models should be fit **per-user** (or per-vendor) on their transaction history
   - Use `changepoint_prior_scale=0.05` for billing data (conservative trend changes)
   - Cache fitted models with `joblib` keyed by `user_id` to avoid re-fitting on every call
   - Score normalization: `score = clip((actual - yhat_upper) / abs(yhat), 0, 1)` when actual > yhat_upper

3. **Scoring Integration:**
   - Add `prophet_weight` to tenant config (default: `0.15`)
   - Rebalance existing weights: `rule=0.25, stat=0.10, if=0.10, ae=0.15, lstm=0.10, prophet=0.15`

---

### GAP 2: K-Means Peer Group Analysis (🔴 Missing Entirely)

**Requirement:** *"Peer Group Analysis: K-Means clustering"*

**Current State:** No clustering or peer-group comparison exists. The system only compares transactions against individual user baselines (z-score, rolling avg). There is no cross-entity peer comparison.

**Why It Matters:** Peer group analysis catches anomalies that look normal for an individual but are outliers compared to similar entities (e.g., a vendor charging 3x more than peers for the same service).

#### Implementation Plan

**Files to Create:**
- `backend/app/tools/ml_tools/kmeans_peer.py` — K-Means peer group tool
- `backend/ml_training/train_kmeans.py` — Cluster fitting script

**Files to Modify:**
- `backend/requirements.txt` — Already has `scikit-learn` ✅
- `backend/app/api/dependencies.py` — Register K-Means tool
- `backend/app/agents/investigator_agent.py` — Add as 7th tool
- `backend/app/services/feature_pipeline.py` — Add peer-group features

**Detailed Steps:**

1. **Create `KMeansPeerTool`** implementing `ITool`:
   ```python
   class KMeansPeerTool(ITool):
       """
       Clusters vendors/users into peer groups based on behavioral features.
       Detects if a transaction deviates from its peer group's norms.
       
       Features for clustering:
       - avg_transaction_amount per vendor
       - transaction_frequency per vendor  
       - avg_z_score per vendor
       - transaction_type distribution
       
       Anomaly scoring:
       - Compute Mahalanobis distance from cluster centroid
       - Normalize to 0-1 range
       """
   ```

2. **Training Script:**
   - Aggregate vendor-level features from the transactions table
   - Fit `KMeans(n_clusters=5, random_state=42)` using `sklearn`
   - Persist model + scaler with `joblib`
   - Log to MLflow

3. **Inference:**
   - Load trained K-Means model
   - For each transaction, determine which cluster its vendor belongs to
   - Calculate distance from cluster centroid
   - If distance > 2σ of cluster spread → flag as peer group outlier

4. **New Feature Pipeline Columns:**
   - `vendor_cluster_id` (INT)
   - `peer_distance_score` (FLOAT) — distance from centroid normalized

---

### GAP 3: Dual RAG Architecture (🔴 Missing Entirely)

**Requirement:** *"Dual RAG: Fact RAG (verbatim contract evidence) + Solver RAG (LLM-powered remediation)"*

**Current State:** The system has basic embedding generation during ingestion and a pgvector column, but there are:
- **No Sentence Transformers** — uses OpenAI embeddings instead
- **No Fact RAG pipeline** — no similarity search to retrieve contract evidence
- **No Solver RAG pipeline** — no remediation playbook generation
- **No contract/evidence data model** — no way to store contracts or reference documents

**Why It Matters:** This is a core differentiator — anomalies need to be enriched with contract evidence ("this invoice exceeds contract terms by 40%") and actionable remediation steps.

#### Implementation Plan

**Files to Create:**
- `backend/app/domain/models/contract.py` — Contract/evidence ORM model
- `backend/app/domain/models/playbook.py` — Remediation playbook ORM model
- `backend/app/infrastructure/database/repositories/contract_repo.py`
- `backend/app/infrastructure/database/repositories/playbook_repo.py`
- `backend/app/services/embedding_service.py` — Sentence Transformer embeddings
- `backend/app/agents/fact_rag_agent.py` — Retrieval-only evidence agent
- `backend/app/agents/solver_rag_agent.py` — LLM remediation agent
- `backend/app/api/v1/contracts.py` — CRUD for contracts/reference docs
- `backend/app/api/v1/evidence.py` — Evidence retrieval endpoint
- `backend/alembic/versions/xxx_add_contracts_playbooks.py`

**Files to Modify:**
- `backend/requirements.txt` — Add `sentence-transformers>=2.2.2`, `langchain>=0.1.0`, `langchain-openai`
- `backend/app/core/interfaces/llm_interface.py` — Add `embed_local()` method
- `backend/app/agents/investigator_agent.py` — Integrate Fact RAG lookup after scoring
- `backend/app/domain/models/anomaly.py` — Add `evidence_refs` JSONB, `remediation` TEXT

**Detailed Steps:**

1. **Fact RAG Pipeline:**
   ```
   Contract Upload → Chunk (500 tokens) → Sentence Transformer Embedding 
   → Store in `contracts` table with pgvector `embedding` column
   
   At anomaly investigation time:
   Transaction context → Embed query → pgvector cosine similarity search
   → Return top-3 verbatim contract excerpts as evidence
   ```
   
   - Model: `all-MiniLM-L6-v2` from Sentence Transformers (384-dim vectors)
   - Storage: New `contracts` table with columns:
     - `id`, `tenant_id`, `vendor_id`, `document_name`, `chunk_text`, `chunk_index`, `embedding` (VECTOR(384))
   - Query: `SELECT chunk_text FROM contracts ORDER BY embedding <=> $query_vector LIMIT 3`

2. **Solver RAG Pipeline:**
   ```
   Anomaly + Fact RAG Evidence → GPT-4 Prompt → Remediation Playbook
   
   Prompt template:
   "Given anomaly: {narrative}, evidence: {contract_excerpts}, 
    generate a 3-step remediation plan with priority and timeline."
   ```
   
   - Store playbooks in `remediations` table linked to `anomalies.id`
   - Columns: `id`, `anomaly_id`, `steps` (JSONB), `priority`, `generated_at`

3. **New DB Tables:**
   ```sql
   CREATE TABLE contracts (
       id UUID PRIMARY KEY,
       tenant_id UUID REFERENCES tenants(id),
       vendor_id VARCHAR(255),
       document_name VARCHAR(500),
       chunk_text TEXT NOT NULL,
       chunk_index INT,
       embedding VECTOR(384),
       uploaded_at TIMESTAMPTZ DEFAULT NOW()
   );
   
   CREATE TABLE remediations (
       id UUID PRIMARY KEY,
       anomaly_id UUID REFERENCES anomalies(id),
       steps JSONB NOT NULL,
       priority VARCHAR(20),
       confidence NUMERIC(4,3),
       generated_at TIMESTAMPTZ DEFAULT NOW()
   );
   ```

4. **Integration Flow:**
   - After `InvestigatorAgent` scores a transaction as Medium/High risk:
     - `FactRAGAgent` retrieves relevant contract snippets
     - `SolverRAGAgent` generates remediation using contract context + anomaly data
     - Both are persisted alongside the anomaly record

---

### GAP 4: Weighted Confidence Scoring Engine (🟡 Partially Exists, Needs Enhancement)

**Requirement:** *"Weighted scoring based on: Model agreement, Model precision, Evidence strength, Historical performance"*

**Current State:** The `_persist_enhanced_anomaly` method in [investigator_agent.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/agents/investigator_agent.py#L177-226) has a basic confidence calculation based on model agreement and data quality. However, it is **missing**:
- **Model precision tracking** — no per-model precision/recall metrics stored
- **Evidence strength** — no RAG evidence integration in scoring
- **Historical performance** — no feedback-loop-based weight adjustment

#### Implementation Plan

**Files to Create:**
- `backend/app/services/confidence_engine.py` — Dedicated confidence scoring module
- `backend/app/domain/models/model_metrics.py` — ORM for per-model performance tracking

**Files to Modify:**
- `backend/app/agents/investigator_agent.py` — Extract confidence logic to `ConfidenceEngine`
- `backend/app/domain/models/anomaly.py` — Add `confidence_breakdown` JSONB

**Detailed Steps:**

1. **`ConfidenceEngine` Class:**
   ```python
   class ConfidenceEngine:
       """
       Computes confidence scores using 4 factors:
       
       1. Model Agreement (0-1): % of models that agree on anomaly/normal
       2. Model Precision (0-1): Historical precision of each triggered model
          - Tracked via user feedback (approve/dismiss)
          - Stored in model_metrics table
       3. Evidence Strength (0-1): Cosine similarity score from Fact RAG
          - 0 if no evidence found, 1 if exact contract match
       4. Historical Performance (0-1): % of past anomalies for this 
          user/vendor that were confirmed (not dismissed)
       
       Final Score = w1*agreement + w2*precision + w3*evidence + w4*historical
       Default weights: [0.3, 0.25, 0.25, 0.2]
       """
       
       async def compute(
           self,
           tool_results: Dict[str, ToolResult],
           evidence_score: float,
           user_id: str,
           vendor_id: str,
           tenant_id: UUID
       ) -> Tuple[float, Dict]:
           # Returns (confidence_float, breakdown_dict)
   ```

2. **Model Metrics Table:**
   ```sql
   CREATE TABLE model_metrics (
       id UUID PRIMARY KEY,
       tenant_id UUID REFERENCES tenants(id),
       model_name VARCHAR(100) NOT NULL,
       true_positives INT DEFAULT 0,
       false_positives INT DEFAULT 0,
       total_predictions INT DEFAULT 0,
       precision NUMERIC(5,4),
       updated_at TIMESTAMPTZ DEFAULT NOW()
   );
   ```

3. **Confidence Breakdown** stored in anomalies:
   ```json
   {
     "model_agreement": 0.80,
     "model_precision": 0.72,
     "evidence_strength": 0.65,
     "historical_performance": 0.55,
     "final_confidence": 0.69
   }
   ```

---

### GAP 5: Enhanced NLP Query Interface (🟡 Partially Exists, Needs Enhancement)

**Requirement:** *"Intent classification, governed query templates, RAG/SQL hybrid response, contextual chains (LangChain)"*

**Current State:** The `SQLCopilotAgent` has basic intent classification (CHAT vs QUERY) and Text-to-SQL, but is missing:
- **Structured Intent Classification** — only distinguishes chat vs query, not specific query types
- **Governed Query Templates** — no pre-built safe query templates
- **RAG/SQL Hybrid** — only does SQL, no vector-based semantic search fallback
- **Contextual Chains** — no LangChain, no conversation memory across turns
- **5+ NL queries** — needs to handle at minimum 5 distinct query patterns

#### Implementation Plan

**Files to Create:**
- `backend/app/agents/nlp/intent_classifier.py` — Multi-class intent classifier
- `backend/app/agents/nlp/query_templates.py` — Governed SQL templates
- `backend/app/agents/nlp/context_chain.py` — LangChain conversation chain

**Files to Modify:**
- `backend/app/agents/sql_copilot_agent.py` — Major refactor
- `backend/requirements.txt` — Add `langchain`, `langchain-openai`

**Detailed Steps:**

1. **Intent Classification (5+ Intents):**
   ```python
   INTENTS = {
       "GREETING": "Hello / How are you",
       "ANOMALY_QUERY": "Show me high risk anomalies",
       "VENDOR_ANALYSIS": "Which vendors have the most anomalies",
       "USER_ANALYSIS": "Show me transactions by user X",
       "TREND_QUERY": "What's the trend of anomalies this month",
       "EVIDENCE_QUERY": "Why was transaction X flagged",
       "REMEDIATION_QUERY": "What should we do about anomaly X",
       "AGGREGATE_QUERY": "How many high risk items this week",
       "COMPARISON_QUERY": "Compare vendor A vs vendor B"
   }
   ```

2. **Governed Query Templates:**
   ```python
   TEMPLATES = {
       "ANOMALY_QUERY": """
           SELECT t.transaction_id, t.amount, t.date, a.risk_level, 
                  a.hybrid_score, a.agent_narrative
           FROM transactions t
           JOIN anomalies a ON a.transaction_id = t.id
           WHERE t.tenant_id = '{tenant_id}'
           AND a.risk_level = '{risk_level}'
           ORDER BY a.hybrid_score DESC
           LIMIT {limit}
       """,
       # ... more templates
   }
   ```
   - Use templates as first pass; only fall back to LLM-generated SQL if template doesn't match

3. **RAG/SQL Hybrid Response:**
   - For `EVIDENCE_QUERY` intents → use Fact RAG (vector search) instead of SQL
   - For `REMEDIATION_QUERY` → use Solver RAG
   - For data queries → use SQL
   - For comparison queries → SQL + LLM summarization

4. **LangChain Contextual Chain:**
   ```python
   from langchain.memory import ConversationBufferWindowMemory
   from langchain.chains import ConversationalRetrievalChain
   
   # Maintain last 5 turns of conversation context
   # Allow follow-up queries like "Show me more details on the first one"
   ```

---

### GAP 6: Feedback & Learning Loop with MLflow (🔴 Missing Entirely)

**Requirement:** *"Feedback tracking and improvement workflows using MLflow"*

**Current State:** 
- MLflow artifacts exist on disk (`backend/mlflow_artifacts/`) suggesting some experimentation was done
- **No feedback endpoint** — users cannot approve/dismiss anomalies
- **No feedback loop** — model weights are never adjusted based on feedback
- **No MLflow integration in code** — no experiment tracking, model registry, or metric logging in the application code

#### Implementation Plan

**Files to Create:**
- `backend/app/api/v1/feedback.py` — Feedback API endpoints
- `backend/app/domain/models/feedback.py` — Feedback ORM model
- `backend/app/domain/schemas/feedback.py` — Pydantic schemas
- `backend/app/infrastructure/database/repositories/feedback_repo.py`
- `backend/app/services/feedback_service.py` — Business logic
- `backend/app/services/mlflow_tracker.py` — MLflow integration service
- `backend/app/services/model_retrainer.py` — Automated retraining trigger
- `backend/alembic/versions/xxx_add_feedback_table.py`

**Files to Modify:**
- `backend/requirements.txt` — Add `mlflow>=2.10.0`
- `backend/app/main.py` — Mount feedback router
- `backend/app/worker.py` — Add retraining Celery task

**Detailed Steps:**

1. **Feedback Data Model:**
   ```sql
   CREATE TABLE feedback (
       id UUID PRIMARY KEY,
       anomaly_id UUID REFERENCES anomalies(id),
       tenant_id UUID REFERENCES tenants(id),
       action VARCHAR(20) NOT NULL, -- 'approved', 'dismissed', 'escalated'
       reviewer_notes TEXT,
       created_by VARCHAR(255),
       created_at TIMESTAMPTZ DEFAULT NOW()
   );
   ```

2. **Feedback API:**
   ```python
   @router.post("/{anomaly_id}/feedback")
   async def submit_feedback(
       anomaly_id: UUID,
       body: FeedbackCreate,  # {action: "approved"|"dismissed", notes: "..."}
       tenant_id: UUID = Depends(get_current_tenant)
   ):
       # 1. Store feedback
       # 2. Update model_metrics (increment TP or FP for each tool that fired)
       # 3. If enough feedback accumulated → trigger retraining
   ```

3. **MLflow Integration:**
   ```python
   class MLflowTracker:
       def __init__(self, tracking_uri: str = "sqlite:///mlflow.db"):
           mlflow.set_tracking_uri(tracking_uri)
       
       def log_training_run(self, model_name: str, metrics: dict, params: dict, artifacts: list):
           with mlflow.start_run(run_name=f"{model_name}_v{version}"):
               mlflow.log_params(params)
               mlflow.log_metrics(metrics)
               for path in artifacts:
                   mlflow.log_artifact(path)
       
       def log_prediction_batch(self, model_name: str, batch_metrics: dict):
           # Track precision, recall, F1 over time
       
       def get_best_model(self, model_name: str) -> str:
           # Return path to best performing model version
   ```

4. **Retraining Workflow:**
   ```
   Feedback accumulated (>50 items) 
   → Celery task: retrain_models
   → For each model (IF, AE, KMeans, Prophet):
       1. Build training set from feedback (approved = true anomaly, dismissed = false positive)
       2. Retrain model with updated labels
       3. Log to MLflow with new metrics
       4. If new model outperforms current → swap model files
       5. Update model_metrics table
   ```

---

## 🟡 Minor Gaps

### GAP 7: Extended Rule-Based Checks

**Requirement:** *"Duplicates, contract overages, expiries, pricing mismatches"*

**Current State:** Rule engine only checks: large transaction, weekend, month-end spike, high frequency, frequency spike.

**Missing Rules:**
- Duplicate transaction detection
- Contract overage detection (requires contract data — depends on GAP 3)
- Contract expiry alerts
- Pricing mismatch vs. contract terms

**Implementation:** Add 4 new rules to [rule_engine.py](file:///Users/lokeshrepaka/Desktop/Finance%20anomoly%20detection/backend/app/tools/data_tools/rule_engine.py), plus a new `DuplicateDetectorTool` that queries the DB for matching `amount + vendor_id + date` within a window.

---

### GAP 8: Sentence Transformers (Local Embeddings)

**Requirement:** *"Embedding-based search using Sentence Transformers"*

**Current State:** Uses OpenAI `text-embedding-3-small` (1536-dim). The project requires **Sentence Transformers** for local, cost-free embeddings.

**Implementation:**
- Add `sentence-transformers` to requirements
- Create `LocalEmbeddingService` using `all-MiniLM-L6-v2` (384-dim)
- Dual embedding strategy: OpenAI for general queries, Sentence Transformers for Fact RAG contract matching
- Update pgvector dimension from 1536 → 384 for contract table

---

### GAP 9: Missing ML Training Scripts

**Current State:** `ml_training/` directory is empty (only contains `artifacts/`). No training scripts exist.

**Required Scripts:**
- `ml_training/train_isolation_forest.py` — With MLflow logging
- `ml_training/train_autoencoder.py` — With MLflow logging
- `ml_training/train_prophet.py` — Per-user Prophet models
- `ml_training/train_kmeans.py` — Peer group clustering
- `ml_training/evaluate_models.py` — Cross-validation & metrics

---

### GAP 10: Synthetic Dataset Testing (~2,400 records)

**Requirement:** *"Test models against ~2,400 synthetic records modeled on Oracle E-Business Suite schemas"*

**Current State:** Test CSVs exist but are generic. Need ERP-like schema with Oracle EBS fields.

**Implementation:**
- Create `backend/scripts/generate_ebs_synthetic.py`
- Generate 2,400 records with EBS-like fields: `AP_INVOICES_ALL`, `AP_CHECKS_ALL`, `PO_HEADERS_ALL` schemas
- Include known anomalies (10-15% anomaly rate) for model validation

---

## 📋 Implementation Priority & Timeline

### Week 1: Models + RAG Foundation
| Day | Task | Gap |
|-----|------|-----|
| 1-2 | Prophet Trend Detection Tool + Training Script | GAP 1 |
| 2-3 | K-Means Peer Group Tool + Training Script | GAP 2 |
| 3-5 | Fact RAG Pipeline (Contract model, Sentence Transformers, pgvector search) | GAP 3a |
| 5 | Solver RAG Pipeline (Remediation generation) | GAP 3b |

### Week 2: Confidence + Feedback
| Day | Task | Gap |
|-----|------|-----|
| 1-2 | Weighted Confidence Scoring Engine | GAP 4 |
| 2-3 | Feedback Loop (API, DB, service) | GAP 6a |
| 3-4 | MLflow Integration (experiment tracking, model registry) | GAP 6b |
| 4-5 | Extended Rule-Based Checks (duplicates, overages, expiry) | GAP 7 |

### Week 3: NLP + Testing + Demo
| Day | Task | Gap |
|-----|------|-----|
| 1-2 | Enhanced NLP Interface (intents, templates, LangChain) | GAP 5 |
| 2-3 | RAG/SQL Hybrid Responses | GAP 5 |
| 3-4 | Synthetic Dataset (2,400 EBS records) + Model Evaluation | GAP 9, 10 |
| 4-5 | End-to-End Integration Testing + Demo Preparation | All |

---

## 🔧 Dependencies to Add to `requirements.txt`

```diff
+ prophet>=1.1.5
+ sentence-transformers>=2.2.2
+ mlflow>=2.10.0
+ langchain>=0.1.0
+ langchain-openai>=0.0.5
+ langchain-community>=0.0.20
```

---

## 📊 Success Criteria Mapping

| Success Criterion | How We Meet It | Gap Addressed |
|---|---|---|
| All 6 anomaly types detected | IF + Prophet + KMeans + AE + Rules + Statistical | 1, 2, 7 |
| Each anomaly has explanation + evidence | Fact RAG + Solver RAG + LLM Narrative | 3, 4 |
| NLP answers 5+ NL queries | 9 intent types with governed templates | 5 |
| Clean API integration | Already in place (FastAPI + DI) | — |
| End-to-end demo | All gaps closed + 2,400 record test | 9, 10 |

---

## Architecture After Implementation

```text
CSV Data → [Ingestion Agent] → Standardized Transactions
                 ↓
[Feature Pipeline] → Computed Features
                 ↓
[Investigator Agent] invokes Tools:
   ├── Tool: Isolation Forest (sklearn)     ✅ Exists
   ├── Tool: Autoencoder (PyTorch)          ✅ Exists
   ├── Tool: Prophet (Trend Detection)      🆕 GAP 1
   ├── Tool: K-Means (Peer Group)           🆕 GAP 2
   ├── Tool: Rule Engine (Extended)         🟡 GAP 7
   └── Tool: Statistical Engine             ✅ Exists
                 ↓
[Confidence Engine] → Weighted Score        🆕 GAP 4
                 ↓
[Fact RAG Agent] → Contract Evidence        🆕 GAP 3a
[Solver RAG Agent] → Remediation Steps      🆕 GAP 3b
                 ↓
Persist → Dashboard + [NLP Copilot]         🟡 GAP 5
                 ↓
User Feedback → [MLflow Tracker]            🆕 GAP 6
→ Model Retraining Loop
```
