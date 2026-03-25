# F1 (Revised) — Agentic Ingestion: Speed Fix + Data Preprocessing + UI Edit Flow

> **Replaces:** Original F01-agentic-data-ingestion.md
> **Version:** 2.0
> **Changes:**
>   1. LLM mapping speed fix — only send column names + 3 sample rows, never full data
>   2. Data validation integrated into ingestion pipeline
>   3. Full preprocessing pipeline after mapping
>   4. UI: show preprocessing report, let user edit, update, then save to DB

---

## 1. 🎯 Feature Goal

The upload flow has 4 distinct stages now:

```
Stage 1: Upload CSV
      ↓
Stage 2: LLM maps columns (FAST — only column names + 3 rows sent to LLM)
      ↓
Stage 3: Data validation + preprocessing runs automatically
      ↓
Stage 4: Show preprocessing report in UI — user can edit → Update → Save to DB
```

**The key principle:** Data is NOT saved to DB until the user clicks "Save".
They must review and approve the preprocessed data first.

---

## 2. 🧩 Backend Plan — Speed Fix for LLM Mapping

### Why It Is Slow Right Now

The current implementation is likely loading the entire DataFrame into the LLM prompt.
Even 1000 rows of CSV data = tens of thousands of tokens = slow + expensive.

### The Fix — Send Only What the LLM Needs

The LLM only needs two things to map columns:
1. The column **names** (a list of strings)
2. **3 sample rows** to understand the data format

That is all. Nothing else. This reduces the LLM payload from potentially 100KB to under 500 bytes.

---

### Updated `_map_columns()` in `agents/ingestion_agent.py`

**Step 1 — Read only the first 3 rows for LLM context:**

```python
def _map_columns(self, df: pd.DataFrame) -> MappingResult:
    # ONLY send column names + first 3 rows — never more
    column_names = df.columns.tolist()

    # Convert only 3 rows to a clean dict — drop NaN for brevity
    sample_rows = (
        df.head(3)
        .fillna("")
        .to_dict(orient="records")
    )

    # Build a compact prompt — the smaller this is, the faster the LLM responds
    user_prompt = f"""
CSV columns: {column_names}

Sample data (first 3 rows):
{json.dumps(sample_rows, indent=2, default=str)}

Map each CSV column to one of these standard fields:
transaction_id, amount, date, user_id, account_id, vendor_id, transaction_type

Return JSON only. No explanation.
"""
    # This call now takes 1–3 seconds instead of 10–30 seconds
    result = self.llm.complete_structured(
        system=MAPPING_SYSTEM_PROMPT,
        user=user_prompt,
        schema=MappingResult
    )
    return result
```

**Step 2 — Cache the mapping result:**

After the LLM maps columns once, cache the result using the column signature as a key.
If the same column names are uploaded again (same client, same ERP export), skip the
LLM call entirely and return the cached mapping instantly.

```python
def _get_cache_key(self, columns: list[str]) -> str:
    # Sort columns so order doesn't matter
    return hashlib.md5("|".join(sorted(columns)).encode()).hexdigest()
```

Store in Redis (if available) or a simple in-memory dict for dev:
```python
_mapping_cache: dict[str, MappingResult] = {}

def _map_columns_cached(self, df: pd.DataFrame) -> MappingResult:
    key = self._get_cache_key(df.columns.tolist())
    if key in _mapping_cache:
        return _mapping_cache[key]   # instant return
    result = self._map_columns(df)
    _mapping_cache[key] = result
    return result
```

**Expected speed improvement:**
- Before: 10–30 seconds (full data in prompt)
- After: 1–3 seconds (3 rows only) + instant on repeat uploads

---

## 3. 🧩 Backend Plan — Two-Phase Upload Architecture

The upload is now split into two API calls:

```
Call 1: POST /api/v1/upload/csv
  → Maps columns via LLM (fast)
  → Runs validation
  → Runs ALL preprocessing
  → Returns preprocessing report + preview data
  → Does NOT save to DB yet
  → Returns a session_id to track this upload

Call 2: POST /api/v1/upload/confirm/{session_id}
  → Receives any user edits to the preprocessed data
  → Saves final clean data to DB
  → Returns row_count + job_id
```

This gives the user full control before anything touches the database.

---

### Step 1 — Upload Session Storage

After preprocessing, store the result temporarily (not in the main DB):

```python
# Use Redis with a 30-minute TTL
# Key: "upload_session:{session_id}"
# Value: JSON of the preprocessed DataFrame + report

class UploadSession(BaseModel):
    session_id: str
    tenant_id: str
    original_filename: str
    column_mapping: dict[str, str]
    preprocessing_report: PreprocessingReport
    preview_rows: list[dict]        # first 50 rows of preprocessed data for UI
    total_rows: int
    created_at: datetime
    expires_at: datetime            # 30 minutes from creation
```

Store in Redis: `redis.setex(f"upload_session:{session_id}", 1800, session.json())`

If Redis is not available: store in a temp directory as a parquet file.

---

### Step 2 — Full Preprocessing Pipeline (`services/preprocessing_service.py`)

This is the main new service. It runs after column mapping and before saving to DB.
Returns a `PreprocessingReport` showing everything it found and fixed.

---

#### Class: `PreprocessingService`

**`run(df: pd.DataFrame, mapping: dict) -> PreprocessingResult`**

Runs all steps below in order. Each step returns the cleaned df + a list of findings.

---

#### Preprocessing Step 1 — Rename Columns

Apply the LLM mapping to standardize column names.

```
Action: df.rename(columns=mapping)
Finding: "Renamed 7 columns to standard schema"
```

---

#### Preprocessing Step 2 — Duplicate Detection & Removal

**2a — Exact duplicates (same transaction_id):**
```
Find: df[df.duplicated(subset=['transaction_id'], keep='first')]
Action: Drop duplicates, keep first occurrence
Finding: "Removed 23 duplicate transaction_id rows"
```

**2b — Near duplicates (same amount + date + user_id within 1 minute):**
```
Find: transactions with same amount + user_id where dates are within 60 seconds
Action: Flag these rows — do NOT auto-remove (could be legitimate repeat payments)
Finding: "Found 5 possible duplicate transactions (same amount + user within 60s) — marked for review"
```

---

#### Preprocessing Step 3 — Missing Value Handling

For each required column, apply the appropriate strategy:

| Column | Strategy | Finding Example |
|--------|----------|-----------------|
| `transaction_id` | Cannot be null — flag row for removal | "12 rows have no transaction_id — will be excluded" |
| `amount` | Cannot be null — flag row | "3 rows have no amount — will be excluded" |
| `date` | Cannot be null — flag row | "1 row has no date — will be excluded" |
| `user_id` | Fill with "UNKNOWN" | "45 rows missing user_id — filled with 'UNKNOWN'" |
| `account_id` | Fill with "UNKNOWN" | "12 rows missing account_id — filled with 'UNKNOWN'" |
| `vendor_id` | Fill with "UNKNOWN" | "8 rows missing vendor_id — filled with 'UNKNOWN'" |
| `transaction_type` | Fill with "UNCLASSIFIED" | "19 rows missing transaction_type — filled with 'UNCLASSIFIED'" |

```python
# Flag rows that cannot be saved (missing critical fields)
critical_nulls = df[
    df['transaction_id'].isna() |
    df['amount'].isna() |
    df['date'].isna()
]
df['_will_be_excluded'] = df.index.isin(critical_nulls.index)
```

---

#### Preprocessing Step 4 — Amount Cleaning & Validation

Financial amount columns often have formatting issues:

**4a — Remove currency symbols and formatting:**
```python
# Handle: "$1,234.56" → 1234.56
# Handle: "1.234,56" (European format) → 1234.56
# Handle: "(1234.56)" (accounting negative) → -1234.56
# Handle: "1234.56 USD" → 1234.56

def clean_amount(value: str) -> Decimal:
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    cleaned = str(value).strip()
    # Remove currency symbols
    cleaned = re.sub(r'[£€$¥₹₩]', '', cleaned)
    # Handle accounting negatives: (1234) → -1234
    if cleaned.startswith('(') and cleaned.endswith(')'):
        cleaned = '-' + cleaned[1:-1]
    # Remove thousand separators (comma or period used as separator)
    # Detect European format: 1.234,56 vs US format: 1,234.56
    if re.search(r'\d{1,3}(\.\d{3})+,\d{2}$', cleaned):
        cleaned = cleaned.replace('.', '').replace(',', '.')
    else:
        cleaned = cleaned.replace(',', '')
    return Decimal(cleaned)

Finding: "Cleaned currency symbols from 1,500 amount values"
Finding: "Converted 23 European-format amounts (1.234,56 → 1234.56)"
Finding: "Converted 5 accounting-format negatives (1234) → -1234"
```

**4b — Negative amount detection:**
```
Find: rows where amount < 0
Action: Do NOT auto-remove — negatives are valid (refunds, reversals)
Finding: "Found 34 negative amounts (refunds/credits) — kept as-is"
```

**4c — Outlier amount detection (statistical):**
```
Find: amounts more than 5 standard deviations from mean
Action: Flag for review, do not remove
Finding: "Found 3 extreme outliers: $892,340 / $1,203,000 / $445,200 — flagged for review"
```

**4d — Zero amount detection:**
```
Find: rows where amount == 0
Action: Flag — zero-amount transactions may be test data or errors
Finding: "Found 7 zero-amount transactions — flagged for review"
```

---

#### Preprocessing Step 5 — Date Parsing & Standardization

Dates in financial data come in dozens of formats:

```python
DATE_FORMATS_TO_TRY = [
    "%Y-%m-%d",           # 2026-03-18 (ISO)
    "%Y-%m-%dT%H:%M:%S",  # 2026-03-18T14:30:00 (ISO with time)
    "%Y-%m-%d %H:%M:%S",  # 2026-03-18 14:30:00
    "%d/%m/%Y",           # 18/03/2026 (UK/India format)
    "%m/%d/%Y",           # 03/18/2026 (US format)
    "%d-%m-%Y",           # 18-03-2026
    "%d %b %Y",           # 18 Mar 2026
    "%d %B %Y",           # 18 March 2026
    "%b %d, %Y",          # Mar 18, 2026
    "%Y%m%d",             # 20260318 (compact)
    "%d.%m.%Y",           # 18.03.2026 (German format)
]

def parse_date(value: str) -> datetime | None:
    for fmt in DATE_FORMATS_TO_TRY:
        try:
            return datetime.strptime(str(value).strip(), fmt)
        except ValueError:
            continue
    return None  # Could not parse
```

**5a — Parse all dates, collect failures:**
```
Finding: "Parsed 1,500 dates successfully using format DD/MM/YYYY"
Finding: "3 dates could not be parsed — rows flagged for review"
```

**5b — Timezone standardization:**
```
Action: Convert all dates to UTC
Finding: "Standardized all dates to UTC timezone"
```

**5c — Future date detection:**
```
Find: dates more than 1 day in the future (likely data entry error)
Action: Flag for review
Finding: "2 transactions have future dates (2027-01-01) — flagged"
```

**5d — Very old date detection:**
```
Find: dates before year 2000 (likely data entry error: 1926 instead of 2026)
Action: Flag for review
Finding: "1 transaction has date 1926-03-18 — likely typo, flagged"
```

---

#### Preprocessing Step 6 — Text Field Cleaning

**6a — Whitespace stripping:**
```python
text_columns = ['transaction_id', 'user_id', 'account_id', 'vendor_id', 'transaction_type']
for col in text_columns:
    df[col] = df[col].astype(str).str.strip()

Finding: "Stripped whitespace from 45 values across text columns"
```

**6b — Case standardization:**
```python
# transaction_type: standardize to UPPER_CASE
df['transaction_type'] = df['transaction_type'].str.upper().str.strip()
# Common normalization: "Credit" → "CREDIT", "debit" → "DEBIT"

Finding: "Standardized transaction_type to uppercase (15 unique values found)"
```

**6c — Special character detection in IDs:**
```python
# transaction_id, user_id should not have special characters
# Flag rows where IDs contain: <>\"'%;()&+
suspicious = df['transaction_id'].str.contains(r'[<>"\';()&+%]', na=False)
Finding: "3 transaction_ids contain special characters — flagged for review"
```

**6d — Whitespace-only values (invisible empties):**
```python
# "   " looks filled but is actually empty
for col in text_columns:
    df[col] = df[col].replace(r'^\s*$', None, regex=True)

Finding: "Converted 8 whitespace-only values to null"
```

---

#### Preprocessing Step 7 — Transaction Type Standardization

Map common variations to canonical values:

```python
TRANSACTION_TYPE_MAPPING = {
    # Credits
    "CREDIT": "CREDIT", "CR": "CREDIT", "C": "CREDIT",
    "DEPOSIT": "CREDIT", "DEP": "CREDIT", "INCOMING": "CREDIT",
    "RECEIPT": "CREDIT",

    # Debits
    "DEBIT": "DEBIT", "DR": "DEBIT", "D": "DEBIT",
    "WITHDRAWAL": "DEBIT", "WD": "DEBIT", "PAYMENT": "DEBIT",
    "OUTGOING": "DEBIT",

    # Transfers
    "TRANSFER": "TRANSFER", "TRF": "TRANSFER", "TXF": "TRANSFER",

    # Refunds
    "REFUND": "REFUND", "REVERSAL": "REFUND", "REV": "REFUND",

    # Fees
    "FEE": "FEE", "CHARGE": "FEE", "SERVICE CHARGE": "FEE",
}

def standardize_transaction_type(value: str) -> str:
    normalized = str(value).upper().strip()
    return TRANSACTION_TYPE_MAPPING.get(normalized, value)

Finding: "Standardized 234 transaction_type values (e.g., 'CR' → 'CREDIT', 'DR' → 'DEBIT')"
Finding: "12 transaction_type values could not be standardized — kept as-is"
```

---

#### Preprocessing Step 8 — Statistical Summary

Compute a summary of the cleaned data for the user to review:

```python
class DataSummary(BaseModel):
    total_rows: int
    valid_rows: int             # rows that will be saved
    excluded_rows: int          # rows with critical missing fields
    flagged_rows: int           # rows that need user review
    date_range_start: date
    date_range_end: date
    total_amount: Decimal
    average_amount: Decimal
    min_amount: Decimal
    max_amount: Decimal
    unique_users: int
    unique_vendors: int
    unique_accounts: int
    transaction_type_breakdown: dict[str, int]  # {"CREDIT": 800, "DEBIT": 650, ...}
    amount_currency_detected: str | None        # "USD" if detectable from symbols
```

---

#### Full `PreprocessingReport` Schema

```python
class PreprocessingFinding(BaseModel):
    step: str           # "duplicate_removal" | "amount_cleaning" | "date_parsing" etc.
    severity: str       # "info" | "warning" | "error"
    message: str        # human-readable description
    affected_rows: int  # how many rows this finding applies to
    action_taken: str   # "removed" | "filled" | "flagged" | "standardized"

class PreprocessingReport(BaseModel):
    session_id: str
    original_row_count: int
    processed_row_count: int
    excluded_row_count: int
    flagged_row_count: int
    column_mapping: dict[str, str]
    findings: list[PreprocessingFinding]
    data_summary: DataSummary
    preview_rows: list[dict]    # first 50 clean rows for table preview
    flagged_rows: list[dict]    # rows that need review (with _flag_reason column)
    excluded_rows: list[dict]   # rows that will not be saved
    can_proceed: bool           # False only if 0 valid rows remain
```

---

### Step 3 — Updated Upload Endpoint

**`POST /api/v1/upload/csv`** — now returns preprocessing report, does NOT save to DB:

```python
@router.post("/csv", response_model=APIResponse[PreprocessingReport])
async def upload_csv(
    file: UploadFile = File(...),
    agent: IngestionAgent = Depends(get_ingestion_agent),
    preprocessing: PreprocessingService = Depends(get_preprocessing_service),
    session_store: UploadSessionStore = Depends(get_session_store),
    request: Request,
):
    # 1. Read file
    contents = await file.read()
    df = pd.read_csv(io.BytesIO(contents))

    # 2. Map columns via LLM (fast — only column names + 3 rows)
    mapping_result = agent.map_columns_fast(df)

    # 3. Run full preprocessing pipeline
    preprocessing_result = preprocessing.run(df, mapping_result.mapping)

    # 4. Store session (NOT in main DB)
    session_id = str(uuid4())
    session_store.save(session_id, preprocessing_result, tenant_id)

    # 5. Return report to frontend — user reviews before saving
    return success_response(preprocessing_result, request.state.request_id)
```

---

### Step 4 — Confirm Endpoint (Save to DB after User Review)

**`POST /api/v1/upload/confirm/{session_id}`**

Request body:
```python
class ConfirmUploadRequest(BaseModel):
    session_id: str
    # User can send back edits to flagged rows
    row_edits: list[RowEdit] | None = None
    # User can choose to include or exclude flagged rows
    include_flagged: bool = False
    # User can choose to exclude specific row indices
    excluded_row_indices: list[int] | None = None

class RowEdit(BaseModel):
    row_index: int
    field: str      # which field was edited
    new_value: str  # the new value
```

Steps inside the endpoint:
1. Load session from Redis by `session_id`
2. If session expired (> 30 min): return 410 Gone — "Session expired, please re-upload"
3. Apply `row_edits` to the preprocessed DataFrame
4. Apply `excluded_row_indices` to filter rows
5. If `include_flagged=False`: also exclude flagged rows
6. Run final validation pass on the edited data
7. Call `txn_repo.bulk_insert()` — save to DB
8. Delete session from Redis
9. Return `{ job_id, row_count, excluded_count, flagged_saved_count }`

---

## 4. 🎨 Frontend Plan

### New Upload Flow (4 steps with UI feedback at each stage)

```
Step 1: Drop Zone       → user selects file
Step 2: Mapping         → show column mapping table (LLM result)
Step 3: Preprocessing   → show full preprocessing report + editable data table
Step 4: Confirm & Save  → user clicks Save → data goes to DB
```

---

### Files to Create / Update

```
src/app/upload/page.tsx                          ← main orchestrator (updated)
src/components/upload/FileDropzone.tsx           ← unchanged
src/components/upload/MappingPreview.tsx         ← unchanged
src/components/upload/PreprocessingReport.tsx    ← NEW
src/components/upload/FindingsBadge.tsx          ← NEW
src/components/upload/DataPreviewTable.tsx       ← NEW (editable table)
src/components/upload/FlaggedRowsPanel.tsx       ← NEW
src/components/upload/ExcludedRowsPanel.tsx      ← NEW
src/components/upload/UploadStepper.tsx          ← NEW (step indicator)
src/hooks/useUploadFlow.ts                       ← NEW (replaces useUpload)
src/services/upload.service.ts                   ← updated
src/types/upload.ts                              ← updated
```

---

### Step 1 — Updated Types (`src/types/upload.ts`)

```typescript
export interface PreprocessingFinding {
  step: string;
  severity: 'info' | 'warning' | 'error';
  message: string;
  affected_rows: number;
  action_taken: string;
}

export interface DataSummary {
  total_rows: number;
  valid_rows: number;
  excluded_rows: number;
  flagged_rows: number;
  date_range_start: string;
  date_range_end: string;
  total_amount: string;
  average_amount: string;
  min_amount: string;
  max_amount: string;
  unique_users: number;
  unique_vendors: number;
  unique_accounts: number;
  transaction_type_breakdown: Record<string, number>;
}

export interface PreprocessingReport {
  session_id: string;
  original_row_count: number;
  processed_row_count: number;
  excluded_row_count: number;
  flagged_row_count: number;
  column_mapping: Record<string, string>;
  findings: PreprocessingFinding[];
  data_summary: DataSummary;
  preview_rows: Record<string, unknown>[];
  flagged_rows: Record<string, unknown>[];
  excluded_rows: Record<string, unknown>[];
  can_proceed: boolean;
}

export interface RowEdit {
  row_index: number;
  field: string;
  new_value: string;
}

export interface ConfirmUploadRequest {
  session_id: string;
  row_edits: RowEdit[];
  include_flagged: boolean;
  excluded_row_indices: number[];
}

export interface ConfirmUploadResponse {
  job_id: string;
  row_count: number;
  excluded_count: number;
  flagged_saved_count: number;
}
```

---

### Step 2 — `UploadStepper` Component

Shows which step the user is on:

```
[1. Upload] → [2. Column Mapping] → [3. Review Data] → [4. Saved ✓]
```

Props: `currentStep: 1 | 2 | 3 | 4`

Each step has an icon, label, and status (active / complete / upcoming).

---

### Step 3 — `PreprocessingReport` Component

This is the main new component. Shows everything the preprocessing pipeline found.

**Layout:**

```
┌─────────────────────────────────────────────────────────────────┐
│ 📊 Data Summary                                                 │
│  1,500 total rows   |   1,465 valid   |   12 excluded   |  23 flagged │
│  Date range: 2026-01-01 to 2026-03-18                          │
│  Total amount: $2,847,329.45   |   Avg: $1,893.28              │
│─────────────────────────────────────────────────────────────────│
│ 🔍 Preprocessing Findings                    [12 findings]     │
│                                                                 │
│  ✅ INFO     Renamed 7 columns to standard schema              │
│  ✅ INFO     Parsed 1,500 dates using DD/MM/YYYY format        │
│  ✅ INFO     Standardized 234 transaction types (CR → CREDIT)  │
│  ⚠️  WARNING  Removed 23 duplicate transaction IDs             │
│  ⚠️  WARNING  45 rows missing user_id — filled with 'UNKNOWN'  │
│  ⚠️  WARNING  Found 5 possible near-duplicate transactions     │
│  ⚠️  WARNING  Found 3 extreme outlier amounts (>5σ)            │
│  ❌ ERROR    12 rows excluded — missing transaction_id         │
│  ❌ ERROR    3 rows excluded — missing amount                  │
│─────────────────────────────────────────────────────────────────│
│ 📋 Transaction Type Breakdown                                   │
│  CREDIT ████████████  850 (57%)                                │
│  DEBIT  █████████░░░  620 (41%)                                │
│  REFUND █░░░░░░░░░░░   30  (2%)                                │
└─────────────────────────────────────────────────────────────────┘
```

Severity colors:
- `info` → green row
- `warning` → amber row
- `error` → red row

---

### Step 4 — `DataPreviewTable` Component (Editable)

Shows the first 50 preprocessed rows in a table. User can edit any cell.

**Props:**
```typescript
interface DataPreviewTableProps {
  rows: Record<string, unknown>[];
  onEdit: (rowIndex: number, field: string, newValue: string) => void;
  editedCells: Set<string>;   // "rowIndex-field" for highlighting edited cells
}
```

**Features:**
- All columns visible: `transaction_id`, `amount`, `date`, `user_id`, `account_id`, `vendor_id`, `transaction_type`
- Clicking any cell makes it editable (input field appears inline)
- Edited cells highlighted in light yellow
- Changes tracked in `useUploadFlow` hook state
- "Update" button at bottom right — applies all pending edits
- Row count shown: "Showing 50 of 1,465 valid rows"

**Columns layout:**
```
| # | Transaction ID | Amount    | Date       | User      | Vendor | Type   |
|---|----------------|-----------|------------|-----------|--------|--------|
| 1 | TXN-001        | $1,234.56 | 2026-03-18 | USER-001  | ACME   | CREDIT |
```

---

### Step 5 — `FlaggedRowsPanel` Component

Collapsible panel showing rows that were flagged (not excluded but need attention).

```
⚠️  23 Flagged Rows  [Show / Hide]
────────────────────────────────────
Include flagged rows in final save? [Toggle: YES / NO]

| # | Transaction ID | Amount      | Flag Reason                          |
|---|----------------|-------------|--------------------------------------|
| 1 | TXN-892        | $892,340.00 | Extreme outlier (>5σ from mean)      |
| 2 | TXN-103        | $0.00       | Zero amount transaction              |
| 3 | TXN-204        | $1,200.00   | Possible near-duplicate of TXN-203   |
```

User can toggle "Include flagged rows" — default OFF.

---

### Step 6 — `ExcludedRowsPanel` Component

Collapsible panel showing rows that will be excluded from the save.

```
❌  12 Excluded Rows (will NOT be saved)  [Show / Hide]
────────────────────────────────────────────────────────
| # | Row | Exclusion Reason          |
|---|-----|---------------------------|
| 1 | 45  | Missing transaction_id    |
| 2 | 102 | Missing amount            |
```

User cannot include excluded rows — these have critical data quality issues.
But they can download them as a CSV to fix manually.

---

### Step 7 — Save Button Area

At the bottom of the Review page:

```
┌────────────────────────────────────────────────────────────────┐
│                                                                │
│  Summary of what will be saved:                               │
│  ✅  1,465 valid rows                                         │
│  ⚠️   23 flagged rows (excluded — toggle above to include)    │
│  ❌  12 rows excluded (critical errors)                       │
│                                                               │
│  [ ← Back to Mapping ]           [ Save to Database → ]      │
│                                                               │
└────────────────────────────────────────────────────────────────┘
```

"Save to Database" button:
- Disabled if `can_proceed = false` (0 valid rows)
- Shows spinner while saving
- On success: navigate to dashboard with toast "✓ 1,465 transactions saved"

---

### Step 8 — `useUploadFlow` Hook (`src/hooks/useUploadFlow.ts`)

Replaces the old `useUpload` hook. Manages the 4-step flow.

```typescript
type UploadStep = 'idle' | 'uploading' | 'reviewing' | 'saving' | 'complete' | 'error';

interface UploadFlowState {
  step: UploadStep;
  file: File | null;
  report: PreprocessingReport | null;
  rowEdits: RowEdit[];
  includeFlagged: boolean;
  excludedRowIndices: number[];
  saveResult: ConfirmUploadResponse | null;
  error: string | null;
}
```

Hook returns:
```typescript
{
  state: UploadFlowState;
  selectFile: (file: File) => void;
  uploadAndPreprocess: () => Promise<void>;   // calls POST /upload/csv
  editCell: (rowIndex: number, field: string, value: string) => void;
  toggleIncludeFlagged: () => void;
  excludeRow: (rowIndex: number) => void;
  saveToDatabase: () => Promise<void>;        // calls POST /upload/confirm
  reset: () => void;
}
```

---

### Step 9 — Upload Page Orchestration (`src/app/upload/page.tsx`)

The page renders different content based on `state.step`:

```typescript
if (state.step === 'idle' || state.step === 'uploading') {
  return <FileDropzoneSection />     // Step 1 + 2
}

if (state.step === 'reviewing') {
  return (
    <>
      <UploadStepper currentStep={3} />
      <MappingPreview mapping={state.report.column_mapping} />
      <PreprocessingReport report={state.report} />
      <DataPreviewTable
        rows={state.report.preview_rows}
        onEdit={editCell}
      />
      <FlaggedRowsPanel
        rows={state.report.flagged_rows}
        included={state.includeFlagged}
        onToggle={toggleIncludeFlagged}
      />
      <ExcludedRowsPanel rows={state.report.excluded_rows} />
      <SaveButtonArea onSave={saveToDatabase} state={state} />
    </>
  )
}

if (state.step === 'complete') {
  return <SuccessScreen result={state.saveResult} />
}
```

---

## 5. 🔄 Integration Flow

```
User uploads CSV
      ↓
POST /api/v1/upload/csv
      ↓
IngestionAgent.map_columns_fast()
  → Only column names + 3 rows sent to LLM
  → Check cache first (instant if seen before)
  → LLM responds in 1-3 seconds
      ↓
PreprocessingService.run()
  → Step 1: Rename columns
  → Step 2: Remove duplicates
  → Step 3: Handle missing values
  → Step 4: Clean amounts (symbols, formats, outliers)
  → Step 5: Parse + standardize dates
  → Step 6: Clean text fields
  → Step 7: Standardize transaction types
  → Step 8: Compute summary stats
  → Returns PreprocessingReport
      ↓
Session saved to Redis (30 min TTL)
      ↓
PreprocessingReport returned to frontend
      ↓
UI renders: Stepper → MappingPreview → Findings → EditableTable → FlaggedRows
      ↓
User reviews, edits cells if needed, toggles flagged rows
      ↓
User clicks "Save to Database"
      ↓
POST /api/v1/upload/confirm/{session_id}
  → Load session from Redis
  → Apply row edits
  → Apply exclusions
  → bulk_insert into transactions table
  → Delete session
  → Return job_id + row_count
      ↓
UI shows success screen → navigate to dashboard
```

---

## 6. ⚠️ Common Mistakes to Avoid

1. **Sending full CSV data to LLM** — only ever send column names + 3 sample rows; the LLM does NOT need more than this to map columns

2. **Saving to DB before user review** — the whole point of the two-phase flow is that nothing touches the DB until the user confirms; do not skip this

3. **Auto-removing flagged rows** — flagged rows (outliers, near-duplicates) are NOT definitively bad; only the user knows if a $900,000 transaction is legitimate; always let the user decide

4. **Not handling European number formats** — `1.234,56` looks like a float but it's `1234.56`; if you naively cast it to float you get `1.234` — completely wrong amount

5. **Not caching the column mapping** — the same client will upload the same ERP export format every month; caching the mapping makes repeat uploads instant

6. **Session expiry with no user feedback** — if the user leaves the review page open for 30 minutes and then clicks Save, the session will be expired; show a countdown timer and re-upload prompt

7. **Allowing edits but not re-validating** — if a user edits an amount cell to "abc", you must validate the edited value before saving; run a lightweight validation pass on `row_edits` before `bulk_insert`

---

## 7. ✅ Definition of Done

### Speed Fix
- [ ] LLM mapping completes in under 3 seconds for any file size
- [ ] Second upload of same column structure returns cached mapping instantly (< 100ms)
- [ ] Verified: only column names + 3 rows are sent in the LLM prompt (check logs)

### Preprocessing Pipeline
- [ ] All 8 preprocessing steps run and produce findings
- [ ] European number format `1.234,56` correctly parsed to `1234.56`
- [ ] Accounting negatives `(1234.56)` correctly parsed to `-1234.56`
- [ ] All 10+ date formats parsed correctly
- [ ] Duplicate transaction_ids removed
- [ ] Near-duplicates flagged (not removed)
- [ ] Outlier amounts flagged (not removed)
- [ ] `transaction_type` standardized (CR → CREDIT, DR → DEBIT etc.)
- [ ] `PreprocessingReport` contains accurate counts matching actual data

### Two-Phase Save Flow
- [ ] `POST /upload/csv` returns report but does NOT insert any rows to DB
- [ ] `POST /upload/confirm` inserts rows to DB correctly
- [ ] Session expires after 30 minutes — returns 410 with clear message
- [ ] Row edits applied correctly before saving
- [ ] Excluded rows never appear in DB

### UI
- [ ] `UploadStepper` shows correct active step throughout the flow
- [ ] `PreprocessingReport` shows all findings with correct severity colors
- [ ] `DataPreviewTable` allows cell editing — edited cells highlighted
- [ ] "Update" button applies edits and re-renders table
- [ ] `FlaggedRowsPanel` toggle correctly includes/excludes flagged rows
- [ ] "Save to Database" button disabled when `can_proceed = false`
- [ ] Success screen shows final row count
- [ ] Session expiry shows re-upload prompt (not a blank error)
