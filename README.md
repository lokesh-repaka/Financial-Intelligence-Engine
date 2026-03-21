# 🛡️ FinGuard AI: Agentic Financial Intelligence

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Frontend-Next.js-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%20(pgvector)-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![OpenAI](https://img.shields.io/badge/AI-GPT--4o%20%2B%20Agentic-412991?logo=openai&logoColor=white)](https://openai.com/)

**FinGuard AI** is an enterprise-grade, agent-centric platform designed for real-time financial anomaly detection and automated risk investigation. Unlike traditional rule-based systems, FinGuard combines **statistical thresholds**, **advanced deep learning (Autoencoders, LSTMs)**, and **Agentic Reasoning** (via LLMs) to identify, score, and explain suspicious transaction behavior.

---

## 🚀 Key Features

- **🧠 Multi-Agent Orchestration:**
  - **Ingestion Agent:** Maps heterogeneous CSV/JSON data to a standard financial schema using LLM-powered semantic matching.
  - **Investigator Agent:** Deep-dives into flagged transactions, gathering evidence from multiple ML models and generating human-readable audit trails.
  - **SQL Copilot:** Natural language interface for querying financial data and generating ad-hoc risk reports.

- **📊 Hybrid Scoring Engine:**
  - **Rules Engine:** Traditional deterministic checks (e.g., velocity, high-value thresholds).
  - **Statistical Engine:** Z-score and behavioral deviation analysis.
  - **ML Suite:** Isolation Forest (outliers), Autoencoders (reconstruction error), and LSTMs (sequence/time-series forecasting).

- **🏢 Enterprise Architecture:**
  - **Multi-Tenant Support:** Isolated data and custom configuration per tenant.
  - **Materiality Logic:** Filter out low-impact anomalies based on customizable dollar thresholds.
  - **Automated Reporting:** Generates high-fidelity Daily/Weekly PDF summaries with AI-driven risk insights.
  - **Semantic Search:** Uses `pgvector` for finding similar suspicious patterns across millions of transactions.

---

## 🛠️ Tech Stack

- **Backend:** Python, FastAPI, SQLAlchemy (Async), Alembic, Pydantic, Celery (Async tasks), Redis.
- **Frontend:** Next.js 14, TypeScript, Tailwind CSS, Lucide Icons.
- **AI/ML:** OpenAI (GPT-4o), PyTorch (Autoencoder/LSTM), Scikit-learn (Isolation Forest).
- **Infrastructure:** PostgreSQL with `pgvector`, Docker Compose.

---

## 🏁 Getting Started

### 1. Prerequisites
- Docker & Docker Compose
- Python 3.10+ & Node.js 20+
- OpenAI API Key

### 2. Infrastructure Setup (PostgreSQL + pgvector)
```bash
docker-compose up -d
```

### 3. Backend Setup
```bash
cd backend
python -m venv .venv
source .venv/bin/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # Add your OPENAI_API_KEY
alembic upgrade head
python app/main.py
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Navigate to `http://localhost:3000` to access the dashboard.

---

## 📁 Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── agents/         # LLM-based autonomous agents
│   │   ├── api/            # FastAPI endpoints (v1)
│   │   ├── infrastructure/ # DB sessions, Repositories, LLM clients
│   │   ├── ml_training/    # Neural network & ML model training scripts
│   │   └── services/       # Core business & reporting logic
│   └── tests/              # Comprehensive integration & unit tests
├── frontend/
│   ├── src/app/            # Next.js App Router (Pages)
│   ├── src/components/     # Modular UI (Anomalies, Dashboard, etc.)
│   └── src/services/       # API abstraction layer
└── docker-compose.yml      # Infrastructure orchestration
```

---

## 📈 Monitoring & Scalability

FinGuard uses **Celery** for background processing (heavy ML inference and data ingestion), allowing the API to remain responsive under high load. The system is designed to scale horizontally, with Redis handling task queuing and state management.

---

## 📄 License
Distributed under the MIT License. See `LICENSE` for more information.
