# F1 — Agentic Data Ingestion (LLM-Powered CSV Schema Mapping) ✅

> **Priority:** P0
> **Status:** ✅ Done
> **Depends on:** F12 (DB), F19 (ILLMClient, interfaces)
> **Blocks:** F2, F3, F4, F5, F6, F7

---

## 1. 🎯 Feature Goal

Allow users to upload any CSV file — even with non-standard column names — and have an
LLM agent automatically map the columns to the standard `transactions` schema.

**Example:** A user uploads a CSV with columns `["Txn Ref", "Amt ($)", "Processed On", "Dept"]`.
The agent maps these to `["transaction_id", "amount", "date", "vendor_id"]` and explains
the mapping. No manual column renaming required.

**Input:** Raw CSV file (any column naming)
**Output:**
- Rows inserted into `transactions` table with standardized columns
- Mapping explanation stored in `mapped_data` JSONB column
- API response: `{ job_id, row_count, column_mapping, validation_errors }`

---

## 2. 🧩 Backend Plan (FastAPI)

### API Endpoint

| Field    | Value                                                |
|----------|------------------------------------------------------|
| URL      | `POST /api/v1/upload/csv`                            |
| Method   | POST                                                 |
| Auth     | Requires `tenant_id` (from API key header, see F14)  |
| Content  | `multipart/form-data` — field name: `file`           |

**Request:** Binary CSV file upload

**Response:**
```json
{
  "success": true,
  "data": {
    "job_id": "uuid",
    "status": "ingested",
    "row_count": 1500,
    "column_mapping": {
      "Txn Ref": "transaction_id",
      "Amt ($)": "amount",
      "Processed On": "date"
    },
    "validation_errors": [],
    "unmapped_columns": ["Internal Code"]
  }
}
```

---

### Step 1 — Create the Pydantic Schemas (`domain/schemas/upload.py`)

```python
ColumnMapping: dict[str, str]   # { "original_col": "standard_col" }

UploadResponse:
  job_id: str
  status: Literal["ingested", "partial", "failed"]
  row_count: int
  column_mapping: ColumnMapping
  validation_errors: list[str]
  unmapped_columns: list[str]

MappingRequest:               # Used internally by Ingestion Agent
  csv_columns: list[str]
  standard_columns: list[str]
  sample_rows: list[dict]     # First 3 rows for context

MappingResult:                # Returned by LLM (structured output)
  mapping: ColumnMapping
  confidence: float
  reasoning: str
```

---

### Step 2 — Create the Ingestion Agent (`agents/ingestion_agent.py`)

This is the core of F1. The agent does two things:
1. **Map columns** using LLM
2. **Validate and clean** the data

#### `IngestionAgent(IAgent)` class structure:

**Constructor:** `__init__(self, llm: ILLMClient, txn_repo: ITransactionRepo)`

**`run(context: AgentContext) -> AgentResult`** — orchestrates steps A through D below.

**Private method A: `_map_columns(df_columns, sample_rows) -> MappingResult`**

Build this system prompt (do NOT change the standard_columns list):
```
You are a financial data schema mapper. Map the given CSV columns to these
standard fields: transaction_id, amount, date, user_id, account_id, vendor_id,
transaction_type. Use sample data to infer meaning. Return JSON only.
Not every standard field needs a mapping. Unmapped fields are ignored.
```

User prompt:
```
CSV columns: {csv_columns}
First 3 rows sample: {sample_rows}
Return: {"mapping": {"csv_col": "standard_col", ...}, "confidence": 0.95, "reasoning": "..."}
```

Call `llm.complete_structured(system, user, schema=MappingResult)`.

**Private method B: `_validate_mapping(mapping, df) -> list[str]`**

Check:
- `amount` column maps to numeric data
- `date` column is parseable (try ISO, `MM/DD/YYYY`, `DD-MM-YYYY`)
- `transaction_id` column values are unique
- `amount` values are non-negative

Return list of error strings (all errors, not fail-fast).

**Private method C: `_transform_dataframe(df, mapping) -> list[dict]`**

- Rename columns using the mapping dict
- Drop unmapped columns
- Parse `date` to UTC timezone-aware datetime
- Cast `amount` to `Decimal`
- Strip whitespace from all string fields
- Add `mapped_data` JSONB: store the original row as `{"original_columns": {...}}`
- Add `raw_csv_row` JSONB: store the full original row

**Private method D: `_persist(records, tenant_id) -> int`**

- Call `txn_repo.bulk_insert(records)` in batches of 1000
- Return count of inserted rows

---

### Step 3 — Create the Upload Route (`api/v1/upload.py`)

```python
router = APIRouter(prefix="/upload")

@router.post("/csv", response_model=APIResponse[UploadResponse])
async def upload_csv(
    file: UploadFile = File(...),
    agent: IngestionAgent = Depends(get_ingestion_agent),
    request: Request,
):
```

Steps inside the route:
1. Validate `file.content_type` is `text/csv` or filename ends in `.csv` — raise `ValidationError` if not
2. Validate file size `< settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024`
3. Read bytes: `contents = await file.read()`
4. Load into pandas: `df = pd.read_csv(io.BytesIO(contents))`
5. Build `AgentContext` with `raw_data={"columns": df.columns.tolist(), "sample": df.head(3).to_dict()}`
6. Call `agent.run(context)`
7. Return `success_response(UploadResponse(...), request.state.request_id)`

Add DI factory in `api/dependencies.py`:
```python
def get_ingestion_agent(
    llm=Depends(get_llm_client),
    repo=Depends(get_transaction_repo)
) -> IngestionAgent:
    return IngestionAgent(llm=llm, txn_repo=repo)
```

---

### Step 4 — Add the Status Endpoint

```
GET /api/v1/upload/status/{job_id}
```
- For Phase 1, ingestion is synchronous — return `{ status: "completed", row_count: N }`
- In Phase 3 (Celery), this will poll a task queue
- Stub this out now so the frontend doesn't need to change later

---

### Edge Cases to Handle

| Case | Handling |
|------|----------|
| LLM returns unmappable columns | Store in `unmapped_columns`, continue with partial mapping |
| LLM call fails (API down) | Raise `LLMError`, return 503, suggest manual mapping retry |
| CSV has 0 data rows | Return 200 with `row_count: 0`, no DB insert |
| Duplicate `transaction_id` | `on_conflict_do_nothing` — log skipped count in response |
| File > 50MB | Return 413 before reading the file |
| Non-UTF-8 encoding | Try `latin-1` fallback in `pd.read_csv(encoding_errors='replace')` |
| LLM confidence < 0.7 | Flag in response: `"low_confidence_mapping": true` — let user review |

---

## 3. 🎨 Frontend Plan (Next.js)

### Files to Create

```
src/app/upload/page.tsx
src/components/upload/FileDropzone.tsx
src/components/upload/UploadProgress.tsx
src/components/upload/ValidationErrors.tsx
src/components/upload/MappingPreview.tsx      ← NEW: shows LLM mapping result
src/hooks/useUpload.ts
src/services/upload.service.ts
src/types/upload.ts
```

### Step 1 — Types (`src/types/upload.ts`)

Mirror the backend response schema exactly:
```typescript
export interface UploadResponse {
  job_id: string;
  status: 'ingested' | 'partial' | 'failed';
  row_count: number;
  column_mapping: Record<string, string>;
  validation_errors: string[];
  unmapped_columns: string[];
}
```

### Step 2 — Upload Service (`src/services/upload.service.ts`)

```typescript
export async function uploadCsv(file: File): Promise<UploadResponse>
```
- Create `FormData`, append `file`
- Call `apiPostForm<UploadResponse>('/upload/csv', formData)`
- Return `response.data`

### Step 3 — `MappingPreview` Component

This is the key new UI element for agentic ingestion.
After a successful upload, show a table:
```
| Your Column    | Mapped To      | Status |
|----------------|----------------|--------|
| Txn Ref        | transaction_id | ✅ Mapped |
| Amt ($)        | amount         | ✅ Mapped |
| Internal Code  | (unmapped)     | ⚠️ Ignored |
```
Props: `mapping: Record<string, string>`, `unmapped: string[]`

Show a warning banner if `unmapped_columns.length > 0`:
> "2 columns could not be mapped and were ignored. Review below."

### Step 4 — `useUpload` Hook (`src/hooks/useUpload.ts`)

State machine:
```typescript
type UploadStatus = 'idle' | 'uploading' | 'mapping' | 'success' | 'partial' | 'error';

type UploadState = {
  status: UploadStatus;
  file: File | null;
  result: UploadResponse | null;
  errorMessage: string | null;
  validationErrors: string[];
}
```

Hook returns: `{ state, selectFile, upload, reset }`

`upload()` logic:
1. Set `status: 'uploading'`
2. Call `uploadService.uploadCsv(state.file)`
3. If `result.unmapped_columns.length > 0`: set `status: 'partial'`
4. Else: set `status: 'success'`
5. Show toast: "✓ N rows ingested" or "⚠️ Partial mapping — review columns"
6. On error: set `status: 'error'`, show error toast

### Step 5 — Upload Page (`src/app/upload/page.tsx`)

Layout:
1. Page header: "Upload Transactions"
2. `<FileDropzone>` — accepts `.csv` only
3. "Upload & Analyze" button (disabled until file selected)
4. `<UploadProgress>` — shows spinner during upload
5. On success/partial: render `<MappingPreview>` below the dropzone
6. On error: render `<ValidationErrors>`
7. "Upload another file" reset button

---

## 4. 🔄 Integration Flow

```
User drags CSV onto FileDropzone
        ↓
useUpload.upload() called
        ↓
POST /api/v1/upload/csv (multipart)
        ↓
Route reads file → builds AgentContext
        ↓
IngestionAgent._map_columns() → LLM API → MappingResult
        ↓
_validate_mapping() → check data types
        ↓
_transform_dataframe() → rename, clean, cast
        ↓
_persist() → bulk insert → PostgreSQL
        ↓
UploadResponse returned
        ↓
useUpload sets status → MappingPreview renders
        ↓
User sees column mapping table + row count
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Not passing sample rows to the LLM** — column names alone are ambiguous; sample data is essential for accurate mapping
2. **Blocking on large CSVs** — for files > 10k rows, read only the first 100 rows into pandas for the mapping step; then stream the full file for insert
3. **Trusting LLM mapping blindly** — always run `_validate_mapping()` after the LLM step; a confident wrong mapping (e.g., mapping `date` to a string field) will corrupt the DB
4. **Not storing `raw_csv_row`** — without it, you can never debug a bad mapping after ingestion
5. **Showing the full `column_mapping` dict as raw JSON in the UI** — render it as a readable table, not a code block

---

## 6. ✅ Definition of Done

- [ ] `POST /api/v1/upload/csv` with a standard CSV returns correct `column_mapping`
- [ ] `POST /api/v1/upload/csv` with non-standard columns (`Txn Ref`, `Amt`) still maps correctly via LLM
- [ ] Low-confidence mapping (< 0.7) is flagged in the response
- [ ] Duplicate rows are skipped silently (`on_conflict_do_nothing`)
- [ ] Non-CSV file upload returns 422 with `VALIDATION_ERROR`
- [ ] File > 50MB returns 413 before any processing
- [ ] `MappingPreview` table renders correctly with mapped and unmapped columns
- [ ] Partial mapping (some unmapped columns) shows warning banner in UI
- [ ] LLM failure returns 503 and does NOT corrupt the DB
- [ ] 10k-row CSV ingestion completes in under 10 seconds
