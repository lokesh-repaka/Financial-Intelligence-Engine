Here is the fully updated **Version 3.0** of the `gemini.md` Implementation Plan. 

I have drastically shifted the architecture. Instead of a rigid, phased pipeline, we are going straight to the **Advanced End-State (Phase 4)** powered by **Agentic AI**. The system now uses LLM-powered agents that utilize statistical and Deep Learning models as *tools*, reasoning through financial data, and providing natural language insights. 

I have also deeply integrated **SOLID principles** into the architecture and folder structure to ensure this is truly a production-grade SaaS.

Below the `gemini.md` file, you will find the **Updated Feature 1** plan, completely redesigned for Agentic Ingestion.

---

# 📄 Financial Intelligence Engine — Implementation Plan (gemini.md)

> **Version:** 3.0 (Agentic & Advanced ML End-State)  
> **Last Updated:** 2026-03-18  
> **Author:** Senior System Architect  
> **Status:** Active Development

---

## Table of Contents

1. [Project Overview](#-1-project-overview)
2. [Agentic Architecture & SOLID Principles](#-2-agentic-architecture--solid-principles)
3. [Features Breakdown](#-3-features-breakdown)
4. [System Architecture](#-4-system-architecture)
5. [Folder Structure](#-5-folder-structure)
6. [Database Schema](#-6-database-schema)
7. [API Design](#-7-api-design)
8. [Implementation Path](#-8-implementation-path)

---

## 🧩 1. Project Overview

### What It Does

The **Financial Intelligence Engine** is a production-grade, Agentic AI anomaly detection system. Instead of relying solely on static rules, it utilizes an autonomous **Multi-Agent System** that acts as an AI Financial Analyst. 

The system ingests varying financial data, uses Deep Learning (Autoencoders/LSTM) and Statistical models as *callable tools*, and outputs highly contextual, human-readable risk narratives. Users can also interact with their data via an intelligent Natural Language Reporting Agent.

### Core Workflow (Agentic)

```text
Varying CSV Data → [ Data Mapping Agent ] → Standardized Transactions Table
                         ↓
[ Orchestrator Agent ] → Assigns batches to [ Investigator Agents ]
                         ↓
[ Investigator Agent ] invokes Tools:
   ├── Tool: Isolation Forest (Outlier detection)
   ├── Tool: Autoencoder (Deep reconstruction error)
   ├── Tool: LSTM (Time-series behavioral shifts)
   └── Tool: Rule Engine (Hard policy violations)
                         ↓
[ Investigator Agent ] reasons over tool outputs → Generates Hybrid Score & Narrative
                         ↓
Persist to DB → Next.js Dashboard & [ Reporting/Chat Agent ]
```

---

## 🏛️ 2. Agentic Architecture & SOLID Principles

To ensure production-grade maintainability, the backend is strictly designed using **SOLID** principles:

- **Single Responsibility (SRP):** Agents only reason. Tools only compute. Repositories only query the DB.
- **Open/Closed (OCP):** New ML models or Agents can be added by implementing the `ITool` or `IAgent` interface without modifying the `Orchestrator`.
- **Liskov Substitution (LSP):** Any LLM provider (OpenAI, Anthropic, Gemini) can be swapped seamlessly by adhering to the `ILLMClient` interface.
- **Interface Segregation (ISP):** Repositories are split (`ITransactionRepo`, `IAnomalyRepo`) so services only depend on the data access methods they actually need.
- **Dependency Inversion (DIP):** FastAPI's `Depends()` is used to inject interfaces (not concrete classes) into routes and services.

---

## 🎯 3. Features Breakdown (Advanced End-State)

| # | Feature | Description |
|---|---------|-------------|
| F1 | **Agentic Data Ingestion** | LLM-powered schema inference. Maps messy CSV columns to standard DB schema automatically. |
| F2 | **Feature Engineering** | Compute time, behavioral, statistical, and frequency features via Pandas/Dask. |
| F3 | **Multi-Model ML Toolset** | Autoencoder, LSTM, and Isolation Forest exposed as Python functions (Tools) for the Agents. |
| F4 | **Investigator Agent** | ReAct (Reasoning + Acting) Agent that queries ML tools, evaluates context, and scores risk (0-100). |
| F5 | **Explainability Agent** | Translates complex model outputs (e.g., "Reconstruction Error: 0.89") into plain-English narratives. |
| F6 | **Copilot / Data Agent** | Chat interface allowing users to ask: *"Show me the highest risk vendors this week."* -> Converts to SQL -> Returns data. |
| F7 | **Real-Time Dashboards** | Next.js App Router streaming dashboard with WebSockets for live agent-thought tracking. |
| F8 | **Enterprise Security** | JWT/API Key Auth, Multi-tenant DB design (Row-Level Security), and Rate Limiting. |

---

## 🏗️ 4. System Architecture

```text
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js)                       │
│  ┌───────────┐  ┌──────────┐  ┌──────────────┐  ┌────────────┐  │
│  │ Dashboard │  │ Upload   │  │ AI Copilot   │  │  Insights  │  │
│  └─────┬─────┘  └────┬─────┘  └──────┬───────┘  └──────┬─────┘  │
│        └─────────────┼───────────────┼─────────────────┘        │
└──────────────────────┼───────────────┼──────────────────────────┘
                       ▼ HTTP / WebSockets
┌─────────────────────────────────────────────────────────────────┐
│                       BACKEND (FastAPI)                         │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                   AGENTIC ORCHESTRATION                   │  │
│  │  ┌──────────────┐ ┌───────────────┐ ┌──────────────────┐  │  │
│  │  │ Data Mapping │ │ Investigator  │ │ Reporting Agent  │  │  │
│  │  │    Agent     │ │    Agent      │ │  (Text-to-SQL)   │  │  │
│  │  └──────┬───────┘ └───────┬───────┘ └────────┬─────────┘  │  │
│  └─────────┼─────────────────┼──────────────────┼────────────┘  │
│            ▼                 ▼                  ▼               │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │                      TOOLKIT / ML                         │  │
│  │  ┌────────────┐  ┌─────────────┐  ┌──────────────────┐    │  │
│  │  │ Autoencoder│  │ LSTM Model  │  │ Base Rule Engine │    │  │
│  │  └────────────┘  └─────────────┘  └──────────────────┘    │  │
│  └───────────────────────────┬───────────────────────────────┘  │
│                              ▼                                  │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │         DATA ACCESS LAYER (Repository Pattern)            │  │
│  └───────────────────────────┬───────────────────────────────┘  │
└──────────────────────────────┼──────────────────────────────────┘
                               ▼
                        ┌──────────────┐
                        │  PostgreSQL  │ (pgvector for semantic search)
                        └──────────────┘
```

---

## 📁 5. Folder Structure

*Structured for Dependency Injection and SOLID Compliance.*

### Backend (FastAPI)
```text
backend/
├── app/
│   ├── main.py
│   ├── config.py
│   │
│   ├── api/                          # Presentation Layer (FastAPI Routes)
│   │   ├── dependencies.py           # Dependency Injection Container (DIP)
│   │   ├── v1/
│   │       ├── upload.py
│   │       ├── copilot.py            # AI Chat endpoints
│   │       └── anomalies.py
│   │
│   ├── core/                         # Core Interfaces (ISP)
│   │   ├── interfaces/
│   │   │   ├── llm_interface.py      # ILLMClient
│   │   │   ├── repo_interface.py     # ITransactionRepo
│   │   │   └── tool_interface.py     # ITool
│   │   ├── exceptions.py
│   │   └── security.py
│   │
│   ├── domain/                       # Enterprise Business Rules (Entities)
│   │   ├── schemas/                  # Pydantic Models (Input/Output)
│   │   └── models/                   # SQLAlchemy ORM Models
│   │
│   ├── agents/                       # Application Business Rules (Agentic logic)
│   │   ├── base_agent.py
│   │   ├── ingestion_agent.py        # Maps CSV columns via LLM
│   │   ├── investigator_agent.py     # ReAct agent for anomaly detection
│   │   └── sql_copilot_agent.py      # Natural language to SQL
│   │
│   ├── tools/                        # Tools callable by Agents
│   │   ├── ml_tools/
│   │   │   ├── autoencoder.py
│   │   │   ├── lstm_forecaster.py
│   │   │   └── isolation_forest.py
│   │   └── data_tools/
│   │       └── query_tools.py
│   │
│   ├── infrastructure/               # Frameworks & Drivers (Implementations)
│   │   ├── database/
│   │   │   ├── session.py
│   │   │   └── repositories/         # Concrete implementation of interfaces
│   │   └── llm/
│   │       └── openai_client.py      # Concrete implementation of ILLMClient
│   │
│   └── services/                     # Traditional Services (Feature Eng.)
│       └── feature_pipeline.py
│
├── ml_training/                      # Offline Deep Learning training scripts
│   ├── train_autoencoder.py
│   └── train_lstm.py
├── tests/
├── requirements.txt
└── .env
```

### Frontend (Next.js App Router)
*(Standard Next.js structure, emphasizing `contexts` for Agent Chat state and WebSockets for real-time progress).*
```text
frontend/
├── src/
│   ├── app/
│   │   ├── dashboard/page.tsx
│   │   ├── copilot/page.tsx          # Chat interface for Data Agent
│   │   └── upload/page.tsx
│   ├── components/
│   │   ├── ai/
│   │   │   ├── AgentThoughtTrail.tsx # Visualizes "Agent is thinking..."
│   │   │   └── ChatMessage.tsx
│   │   └── anomalies/
│   │       └── NarrativeCard.tsx     # Explains WHY it's an anomaly
│   ├── hooks/
│   │   └── useAgentSocket.ts         # WebSocket hook for live updates
│   ├── services/
│   │   └── api.ts                    # Axios client
│   └── types/
```

---

## 🗄️ 6. Database Schema (Updates)

*Added multi-tenant (`tenant_id`) and pgvector capabilities.*

- **`tenants`**: `id`, `name`, `api_key`
- **`transactions`**: `id`, `tenant_id`, `mapped_data` (JSONB), `amount`, `date`, `raw_text`
- **`anomalies`**: `txn_id`, `hybrid_score`, `agent_narrative` (TEXT), `confidence`, `tools_used` (JSONB)
- **`agent_logs`**: Traceability for AI decisions (Observation, Thought, Action).

---

## 🚀 8. Implementation Path (Direct to Advanced)

1. **Sprint 1: Core & Agentic Ingestion**
   - Setup FastAPI with DI container and Interface architecture.
   - Implement `ILLMClient` (OpenAI).
   - Build **Feature 1** (Agentic Ingestion): Upload CSV -> LLM maps columns -> Save to DB.
2. **Sprint 2: ML Tooling & Feature Engineering**
   - Build Pandas feature engineering pipeline.
   - Train and wrap Autoencoder & LSTM into `ITool` implementations.
3. **Sprint 3: Investigator Agent**
   - Build the ReAct Agent using LangGraph or custom prompt loops.
   - Connect Agent to ML Tools and Database.
4. **Sprint 4: Copilot & Frontend**
   - Build Next.js Dashboard.
   - Implement Text-to-SQL Reporting Agent.
   - Implement WebSocket streaming for Agent thoughts.


follow below order of implementation
1.  F12  →  ✅ Data Storage Layer (DB tables, migrations, repositories)
2.  F19  →  ✅ DI Container + Interfaces (ILLMClient, ITool, IAgent, envelope)
3.  F14  →  ✅ Auth + API Key (secure everything before building features)
4.  F13  →  ✅ Multi-Tenant Support (tenant_id isolation baked in from day 1)
5.  F1   →  ✅ Agentic Data Ingestion (CSV upload + LLM column mapping)
6.  F2   →  ✅ Feature Engineering (compute all features after ingestion)
7.  F3   →  ✅ Rule-Based Engine (first tool, simplest to build)
8.  F4   →  ✅ Statistical Engine (second tool, z-score + deviation)
9.  F5   →  ✅ Isolation Forest ML Engine (third tool, needs F2 features)
10. F6   →  ✅ Hybrid Risk Scoring (combines F3 + F4 + F5 scores)
11. F7   →  ✅ Explainability Engine (LLM narrative, part of Investigator Agent)
12. F8   →  ✅ Anomaly Dashboard (first UI, reads from anomalies table)
13. F11  →  ✅ Materiality Filter (configure before reports)
14. F9   →  ✅ Model Insights Panel (aggregations on top of F8 data)
15. F10  →  ✅ Reporting System (daily/weekly/impact reports)
16. F15  →  ✅ Scheduled Processing (Celery + Redis, automate the pipeline)
17. F18  →  ✅ WebSocket Live Tracking (stream agent thoughts in real-time)
18. F17  →  ✅ AI Copilot / Chat Agent (Text-to-SQL, needs all data populated)
19. F5b  →  ✅ Autoencoder (retrain pipeline with deep learning)
20. F5c  →  ✅ LSTM Time-Series (most complex ML model, build last)
21. F16  →  ✅ Export PDF/CSV (build last, depends on reports being stable)
22. F28  →  ✅ Admin Console (System Config, Model Governance, Data Health)

Phase 1: Visibility & Control (The Foundation)
   1. F20 — ✅ Experiment Tracking (MLflow): Log every run so you can see if "Anomaly %" is improving.
   2. F21 — ✅ Model Registry: Load models by alias (e.g., Production) instead of file paths to enable safe rollbacks.

  Phase 2: The Data Flywheel (Auditor Feedback)
   3. F22 — ✅ Data Validation (Great Expectations): Catch bad data before it breaks a training run.
   4. F26 — Continuous Learning Loop: Add the "Thumbs Up/Down" buttons to the frontend. You need these labels to make retraining
      valuable.

  Phase 3: Automation & Scaling (MLOps)
   5. F23/F27 — Automated Triggers: Set up the Sunday cron job and the 10,000-transaction trigger via Celery.
   6. F25 — Data Versioning (DVC): Snapshot the exact data used for each version so you can reproduce old results.
   7. F24 — Model Monitoring (Evidently): Detect drift to know when the automated system needs human intervention.

  Why this order? You shouldn't automate retraining (Phase 3) until you have a way to track the models (Phase 1) and a source of
  human-corrected labels (Phase 2).
                                                