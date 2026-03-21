# F19 — SOLID DI Container + Core Interfaces ✅

> **Priority:** P0 — Build right after F12. All agents and services depend on these interfaces.
> **Status:** ✅ Done
> **Depends on:** F12 (DB models exist)
> **Blocks:** F1, F17 (agents need ILLMClient)

---

## 1. 🎯 Feature Goal

Define the contract layer: abstract interfaces for the LLM client, every ML tool, and
every agent. This means new models or LLM providers can be added without touching
existing code — satisfying **OCP** and **LSP**.

**Input:** Nothing (pure Python ABCs)
**Output:** Importable interfaces that all agents, tools, and routes depend on.
Also produces the concrete `OpenAIClient` and the FastAPI DI wiring.

---

## 2. 🧩 Backend Plan (FastAPI)

### Step 1 — LLM Interface (`core/interfaces/llm_interface.py`)

Define abstract class `ILLMClient`:
```
ILLMClient (ABC):
  + complete(system_prompt: str, user_prompt: str, temperature: float) -> str
    """Send a prompt, return the text response."""

  + complete_structured(system_prompt: str, user_prompt: str, schema: type[BaseModel]) -> BaseModel
    """Send a prompt, parse response as a Pydantic model (JSON mode)."""

  + embed(text: str) -> list[float]
    """Return embedding vector for semantic search (pgvector)."""
```
No implementation here — only the contract.

---

### Step 2 — Tool Interface (`core/interfaces/tool_interface.py`)

Define abstract class `ITool`:
```
ITool (ABC):
  + name: str              (class attribute — e.g. "isolation_forest")
  + description: str       (what the tool does, shown to Agent in prompt)

  + run(input_data: dict) -> ToolResult
    """Execute the tool with given data, return scored result."""

ToolResult (Pydantic BaseModel):
  + score: float           (0.0 – 1.0 normalized anomaly score)
  + is_anomaly: bool
  + raw_output: dict       (model-specific details for explainability)
  + confidence: float
```

---

### Step 3 — Agent Interface (`core/interfaces/agent_interface.py`)

Define abstract class `IAgent`:
```
IAgent (ABC):
  + name: str

  + run(context: AgentContext) -> AgentResult
    """Execute the agent's reasoning loop."""

AgentContext (Pydantic BaseModel):
  + transaction_id: UUID | None
  + raw_data: dict            (flexible input)
  + tenant_id: UUID | None
  + metadata: dict            (extra key-value context)

AgentResult (Pydantic BaseModel):
  + success: bool
  + output: dict
  + thoughts: list[str]       (ReAct trace for logging)
  + error: str | None
```

---

### Step 4 — Concrete LLM Client (`infrastructure/llm/openai_client.py`)

Implement `OpenAIClient(ILLMClient)`:
- Constructor: `__init__(self, api_key: str, model: str = "gpt-4o")`
- `complete()`: calls `openai.chat.completions.create()` with given prompts
- `complete_structured()`: uses `response_format={"type": "json_object"}`, then
  parses with Pydantic `model.model_validate_json(response)`
- `embed()`: calls `openai.embeddings.create(model="text-embedding-3-small")`
- Wrap all calls in `try/except` — raise custom `LLMError` on failure

Add to `config.py` settings:
```
OPENAI_API_KEY: str
OPENAI_MODEL: str = "gpt-4o"
LLM_TEMPERATURE: float = 0.2
```

---

### Step 5 — DI Container Wiring (`api/dependencies.py`)

Extend the existing `dependencies.py` from F12:
```python
# Singleton pattern — create once, reuse across requests
_llm_client: ILLMClient | None = None

def get_llm_client() -> ILLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = OpenAIClient(api_key=settings.OPENAI_API_KEY)
    return _llm_client

# Routes use:  llm: ILLMClient = Depends(get_llm_client)
```

---

### Step 6 — Common API Response Envelope (`domain/schemas/common.py`)

All API responses must use this wrapper:
```python
class APIResponse(BaseModel, Generic[T]):
    success: bool
    data: T | None
    error: ErrorDetail | None
    meta: ResponseMeta

class ErrorDetail(BaseModel):
    code: str      # e.g. "VALIDATION_ERROR", "LLM_ERROR", "NOT_FOUND"
    message: str
    details: dict | None = None

class ResponseMeta(BaseModel):
    timestamp: datetime
    request_id: str    # UUID, injected by middleware

class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    pages: int
```

Helper functions:
- `success_response(data, request_id) -> APIResponse`
- `error_response(code, message, details, request_id) -> APIResponse`

---

### Step 7 — Request ID Middleware (`main.py`)

Add middleware that:
1. Generates `request_id = str(uuid4())` per request
2. Sets `request.state.request_id = request_id`
3. Adds `X-Request-ID` response header

---

### Step 8 — Global Error Handlers (`main.py`)

Register handlers for:
- `ValidationError` → 422 with `VALIDATION_ERROR` code
- `NotFoundError` → 404 with `NOT_FOUND` code
- `LLMError` → 503 with `LLM_UNAVAILABLE` code
- `ProcessingError` → 500 with `PROCESSING_ERROR` code
- `Exception` (catch-all) → 500 with `INTERNAL_ERROR` code

All use `error_response()` helper — consistent shape always.

---

## 3. 🎨 Frontend Plan (Next.js)

Mirror the backend envelope types in `src/types/api.ts`:
```typescript
export interface APIResponse<T> {
  success: boolean;
  data: T | null;
  error: ErrorDetail | null;
  meta: ResponseMeta;
}
export interface ErrorDetail { code: string; message: string; details?: Record<string, unknown>; }
export interface ResponseMeta { timestamp: string; request_id: string; }
export interface PaginatedResponse<T> { items: T[]; total: number; page: number; pages: number; }
```

Update `src/services/api.ts` (Axios instance):
- Response interceptor: extract `response.data` (unwrap Axios)
- On error: extract `response.data.error` if present, else create `NETWORK_ERROR`
- Export typed helpers: `apiGet<T>()`, `apiPost<T>()`, `apiPostForm<T>()`

---

## 4. 🔄 Integration Flow

```
New LLM provider needed (e.g. Anthropic)
      ↓
Create AnthropicClient(ILLMClient) in infrastructure/llm/
      ↓
Change get_llm_client() to return AnthropicClient
      ↓
Zero changes to agents, services, or routes
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Putting business logic in the interface** — ABCs are contracts only; no `if/else`, no DB calls
2. **Importing `OpenAIClient` directly in agents** — always inject `ILLMClient` via constructor; agents must not know which LLM they use
3. **Forgetting `Generic[T]` on `APIResponse`** — without it, Pydantic can't validate typed responses
4. **Making `get_llm_client()` create a new client per request** — LLM clients are expensive to initialize; use the singleton pattern
5. **Using `dict` return types instead of `ToolResult`** — typed returns prevent silent bugs downstream

---

## 6. ✅ Definition of Done

- [ ] `ILLMClient`, `ITool`, `IAgent` are importable ABCs with no concrete code
- [ ] `OpenAIClient` passes a basic `complete("Hello")` test (smoke test, requires API key)
- [ ] `complete_structured()` returns a parsed Pydantic model, not raw JSON string
- [ ] `get_llm_client()` returns the same instance on repeated calls (singleton verified)
- [ ] Every API response matches the envelope shape (test with `/health` endpoint)
- [ ] `X-Request-ID` header present on every response
- [ ] All 4 custom exception types raise and are caught by global handlers
- [ ] TypeScript `APIResponse<T>` type is used in at least one service call
