# Fix Plan — Auth Role Separation + Per-Tenant ML Models

> **Fixes Two Critical Architectural Issues:**
> - FIX-01: Admin vs Tenant auth separation with role-based access
> - FIX-02: Per-tenant ML models replacing the broken centralized model

> **Priority:** P0 — Fix these before onboarding any real tenants
> **Touches:** Auth, DB schema, DI container, ML training, frontend routing

---

## 📋 Build Order for These Fixes

```
FIX-01-A: DB changes (admin table + role column)
      ↓
FIX-01-B: Backend auth logic (admin login, tenant login, JWT with roles)
      ↓
FIX-01-C: Route guards (admin routes protected, tenant routes protected)
      ↓
FIX-01-D: Frontend auth (two login pages, role-based sidebar, route guards)
      ↓
FIX-02-A: Per-tenant model storage structure
      ↓
FIX-02-B: Per-tenant ML training scripts
      ↓
FIX-02-C: DI container loads correct tenant model per request
      ↓
FIX-02-D: Cold start shared model for new tenants
      ↓
FIX-02-E: Admin model registry shows per-tenant models
```

---
---

# ═══════════════════════════════════════════════════════════
# FIX-01 — ADMIN vs TENANT AUTH SEPARATION
# ═══════════════════════════════════════════════════════════

## 1. 🎯 Goal

Two completely separate login systems, two completely separate dashboards.
Zero overlap in what each role can see or do.

```
WHO            LOGIN METHOD           SEES
─────────────────────────────────────────────────────────
Admin          username + password    Everything: all tenants,
               at /admin/login        model registry, pipeline,
                                      system config, MLflow

Tenant User    API Key                Only their own data:
               at /login              upload, dashboard, reports,
                                      anomalies, copilot
                                      NOTHING admin-related
```

---

## 2. 🧩 Backend Plan

### Step 1 — Database Changes

#### New table: `admins`

```sql
CREATE TABLE admins (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username    VARCHAR(100) NOT NULL UNIQUE,
    email       VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,    -- bcrypt hashed
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    last_login  TIMESTAMPTZ
);
```

Seed one admin on first deployment:
```python
# scripts/seed_admin.py
# Run once: python scripts/seed_admin.py
# Creates admin with username from ADMIN_USERNAME env var
# Password from ADMIN_PASSWORD env var (must be changed after first login)
```

#### Update `tenants` table

Add display name and status:
```sql
ALTER TABLE tenants ADD COLUMN display_name VARCHAR(255);
ALTER TABLE tenants ADD COLUMN status VARCHAR(20) DEFAULT 'active'
    CHECK (status IN ('active', 'suspended', 'trial'));
ALTER TABLE tenants ADD COLUMN created_by UUID REFERENCES admins(id);
ALTER TABLE tenants ADD COLUMN last_active TIMESTAMPTZ;
```

---

### Step 2 — JWT Token Design

Two different token shapes. This is critical — the role in the token is what
all route guards check.

#### Admin JWT payload:
```python
{
    "sub": "admin_id_uuid",
    "role": "admin",
    "username": "superadmin",
    "exp": <15 minutes from now>,
    "iat": <issued at>,
    "type": "access"
}
```

#### Tenant JWT payload:
```python
{
    "sub": "tenant_id_uuid",
    "role": "tenant",
    "display_name": "Acme Corp",
    "exp": <15 minutes from now>,
    "iat": <issued at>,
    "type": "access"
}
```

Both share the same JWT secret but have different `role` values.
Any route that checks `role == "admin"` will reject a tenant token automatically.

---

### Step 3 — Auth Service (`core/auth_service.py`)

```python
class AuthService:

    def __init__(self, admin_repo: IAdminRepo, tenant_repo: ITenantRepo):
        self.admin_repo = admin_repo
        self.tenant_repo = tenant_repo

    # ── ADMIN AUTH ──────────────────────────────────────

    def login_admin(self, username: str, password: str) -> TokenPair:
        """
        Verify admin credentials. Return access + refresh token pair.
        Raise AuthError if credentials wrong.
        """
        admin = self.admin_repo.get_by_username(username)
        if not admin:
            raise AuthError("Invalid credentials")   # never say "user not found"
        if not bcrypt.checkpw(password.encode(), admin.password_hash.encode()):
            raise AuthError("Invalid credentials")
        if not admin.is_active:
            raise AuthError("Account is deactivated")

        self.admin_repo.update_last_login(admin.id)

        access_token  = self._create_token(sub=str(admin.id), role="admin",
                                           username=admin.username,
                                           expires_minutes=15)
        refresh_token = self._create_token(sub=str(admin.id), role="admin",
                                           expires_minutes=60*24*7,  # 7 days
                                           token_type="refresh")
        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    # ── TENANT AUTH ──────────────────────────────────────

    def login_tenant(self, api_key: str) -> TokenPair:
        """
        Verify tenant API key. Return access + refresh token pair.
        """
        # Hash the incoming key and look up in DB
        tenant = self.tenant_repo.get_by_api_key_hash(
            hashlib.sha256(api_key.encode()).hexdigest()
        )
        if not tenant:
            raise AuthError("Invalid API key")
        if tenant.status == "suspended":
            raise AuthError("Account suspended — contact support")

        self.tenant_repo.update_last_active(tenant.id)

        access_token  = self._create_token(sub=str(tenant.id), role="tenant",
                                           display_name=tenant.display_name,
                                           expires_minutes=15)
        refresh_token = self._create_token(sub=str(tenant.id), role="tenant",
                                           expires_minutes=60*24*7,
                                           token_type="refresh")
        return TokenPair(access_token=access_token, refresh_token=refresh_token)

    # ── SHARED ───────────────────────────────────────────

    def verify_token(self, token: str) -> dict:
        """Decode and validate JWT. Raise AuthError if expired or invalid."""
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY,
                                 algorithms=[settings.JWT_ALGORITHM])
            if payload.get("type") == "refresh":
                raise AuthError("Refresh token cannot be used as access token")
            return payload
        except jwt.ExpiredSignatureError:
            raise AuthError("Token expired")
        except jwt.InvalidTokenError:
            raise AuthError("Invalid token")

    def refresh_access_token(self, refresh_token: str) -> str:
        """Exchange a valid refresh token for a new access token."""
        payload = jwt.decode(refresh_token, settings.JWT_SECRET_KEY,
                             algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != "refresh":
            raise AuthError("Not a refresh token")
        # Issue new short-lived access token with same role + sub
        return self._create_token(
            sub=payload["sub"],
            role=payload["role"],
            expires_minutes=15
        )

    def _create_token(self, sub: str, role: str, expires_minutes: int,
                      token_type: str = "access", **extra) -> str:
        payload = {
            "sub": sub,
            "role": role,
            "type": token_type,
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(minutes=expires_minutes),
            **extra
        }
        return jwt.encode(payload, settings.JWT_SECRET_KEY,
                          algorithm=settings.JWT_ALGORITHM)
```

---

### Step 4 — Auth Endpoints (`api/v1/auth.py`)

```python
router = APIRouter(prefix="/auth")

# Admin login
@router.post("/admin/login", response_model=APIResponse[TokenPair])
async def admin_login(body: AdminLoginRequest, request: Request):
    """
    Body: { username: str, password: str }
    Returns: { access_token, refresh_token, token_type: "bearer" }
    """
    tokens = auth_service.login_admin(body.username, body.password)
    return success_response(tokens, request.state.request_id)

# Tenant login
@router.post("/tenant/login", response_model=APIResponse[TokenPair])
async def tenant_login(body: TenantLoginRequest, request: Request):
    """
    Body: { api_key: str }
    Returns: { access_token, refresh_token, token_type: "bearer" }
    """
    tokens = auth_service.login_tenant(body.api_key)
    return success_response(tokens, request.state.request_id)

# Refresh token
@router.post("/refresh", response_model=APIResponse[AccessTokenResponse])
async def refresh_token(body: RefreshTokenRequest, request: Request):
    new_access = auth_service.refresh_access_token(body.refresh_token)
    return success_response({"access_token": new_access}, request.state.request_id)

# Who am I (useful for frontend to hydrate on page load)
@router.get("/me", response_model=APIResponse[MeResponse])
async def get_me(current_user = Depends(require_any_auth)):
    return success_response(current_user, request.state.request_id)
```

---

### Step 5 — FastAPI Dependencies (`api/dependencies.py`)

These are the guards that every route uses. Import and use via `Depends()`.

```python
# ── CORE TOKEN EXTRACTOR ─────────────────────────────────────────

def _extract_token(request: Request) -> str:
    """Pull Bearer token from Authorization header. Raise 401 if missing."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization token")
    return auth_header.split(" ")[1]

# ── ROLE-SPECIFIC GUARDS ─────────────────────────────────────────

def require_admin(request: Request) -> dict:
    """
    Use on any admin-only route.
    Raises 401 if no token, 403 if token is for a tenant.

    Usage in route: current_admin = Depends(require_admin)
    """
    token = _extract_token(request)
    payload = auth_service.verify_token(token)
    if payload["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required. Tenant accounts cannot access this resource."
        )
    return payload   # { sub, role, username }

def require_tenant(request: Request) -> dict:
    """
    Use on any tenant-only route.
    Raises 401 if no token, 403 if token is for admin.
    Also injects tenant_id into the request for data isolation.

    Usage in route: current_tenant = Depends(require_tenant)
    """
    token = _extract_token(request)
    payload = auth_service.verify_token(token)
    if payload["role"] != "tenant":
        raise HTTPException(
            status_code=403,
            detail="This endpoint is for tenant accounts only."
        )
    return payload   # { sub (= tenant_id), role, display_name }

def require_any_auth(request: Request) -> dict:
    """
    Use on shared routes (e.g. /auth/me, /health with auth).
    Accepts both admin and tenant tokens.
    """
    token = _extract_token(request)
    return auth_service.verify_token(token)

# ── CONVENIENCE EXTRACTORS ───────────────────────────────────────

def get_current_tenant_id(current_tenant = Depends(require_tenant)) -> UUID:
    """
    Convenience: extract just the tenant_id UUID from a tenant request.
    Use this in all data routes to ensure tenant isolation.

    Usage: tenant_id: UUID = Depends(get_current_tenant_id)
    """
    return UUID(current_tenant["sub"])
```

---

### Step 6 — Apply Guards to ALL Existing Routes

Go through every route file and add the correct dependency.

#### Admin routes (`api/v1/` files that admins use):

```python
# api/v1/tenants.py — ADMIN ONLY
@router.get("/tenants", dependencies=[Depends(require_admin)])
@router.post("/tenants", dependencies=[Depends(require_admin)])
@router.delete("/tenants/{id}", dependencies=[Depends(require_admin)])

# api/v1/models.py — ADMIN ONLY
@router.get("/models", dependencies=[Depends(require_admin)])
@router.post("/models/{name}/promote", dependencies=[Depends(require_admin)])

# api/v1/pipeline.py — ADMIN ONLY (for now — later tenant can trigger their own)
@router.post("/pipeline/run", dependencies=[Depends(require_admin)])

# api/v1/monitoring.py — ADMIN ONLY
@router.get("/monitoring/drift/latest", dependencies=[Depends(require_admin)])

# api/v1/config.py — ADMIN ONLY
@router.get("/config/thresholds", dependencies=[Depends(require_admin)])
@router.put("/config/thresholds", dependencies=[Depends(require_admin)])
```

#### Tenant routes (data routes):

```python
# api/v1/upload.py — TENANT ONLY
@router.post("/upload/csv")
async def upload_csv(
    file: UploadFile,
    tenant_id: UUID = Depends(get_current_tenant_id),  # auto-extracted
    ...
):

# api/v1/anomalies.py — TENANT ONLY
@router.get("/anomalies")
async def list_anomalies(
    tenant_id: UUID = Depends(get_current_tenant_id),
    ...
):
    # tenant_id is automatically from the JWT — tenant CANNOT pass another tenant's ID
    return anomaly_repo.list_paginated(tenant_id=tenant_id, ...)

# Same pattern for: transactions, dashboard, reports, copilot, insights
```

**Critical rule:** Every single data query MUST use `tenant_id` from the JWT token,
never from a query parameter. A tenant must never be able to pass `?tenant_id=other_tenant_uuid`
and see someone else's data.

---

### Step 7 — Pydantic Schemas for Auth (`domain/schemas/auth.py`)

```python
class AdminLoginRequest(BaseModel):
    username: str
    password: str

class TenantLoginRequest(BaseModel):
    api_key: str

class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    role: str           # "admin" or "tenant" — frontend uses this to redirect

class AccessTokenResponse(BaseModel):
    access_token: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class MeResponse(BaseModel):
    role: str
    id: str
    display_name: str | None   # for tenant
    username: str | None       # for admin
```

---

### Step 8 — Add to Config (`config.py`)

```python
JWT_SECRET_KEY: str           # long random string, store in .env
JWT_ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
REFRESH_TOKEN_EXPIRE_DAYS: int = 7
ADMIN_USERNAME: str           # for seed script only
ADMIN_PASSWORD: str           # for seed script only — change after first login
```

---

## 3. 🎨 Frontend Plan

### Two Completely Separate Login Pages

```
/admin/login   → AdminLoginPage   (username + password form)
/login         → TenantLoginPage  (API key input form)
```

Neither page should link to the other in a visible way.

---

### Step 1 — Auth Context (`src/context/AuthContext.tsx`)

Single source of truth for auth state across the entire app:

```typescript
interface AuthState {
  isAuthenticated: boolean;
  role: 'admin' | 'tenant' | null;
  userId: string | null;
  displayName: string | null;
  accessToken: string | null;
  refreshToken: string | null;
}

interface AuthContextValue {
  auth: AuthState;
  loginAdmin: (username: string, password: string) => Promise<void>;
  loginTenant: (apiKey: string) => Promise<void>;
  logout: () => void;
  refreshAccessToken: () => Promise<void>;
}
```

Store tokens in `localStorage` (or `httpOnly` cookie for production).
On app load: read stored tokens → call `GET /auth/me` to validate → hydrate state.

---

### Step 2 — Admin Login Page (`src/app/admin/login/page.tsx`)

```
┌─────────────────────────────────────────┐
│           FinIntel AI                   │
│         Admin Console                   │
│─────────────────────────────────────────│
│  Username                               │
│  [ _________________________ ]          │
│                                         │
│  Password                               │
│  [ _________________________ ]  👁       │
│                                         │
│  [ Sign In as Administrator ]           │
│                                         │
│  ⚠️  This login is for system           │
│     administrators only.                │
└─────────────────────────────────────────┘
```

On success:
- Store tokens in AuthContext
- Redirect to `/admin/dashboard`

On error:
- Show "Invalid username or password" (never specify which was wrong)
- Lock form for 2 seconds after failed attempt (prevent brute force)

---

### Step 3 — Tenant Login Page (`src/app/login/page.tsx`)

```
┌─────────────────────────────────────────┐
│           FinIntel AI                   │
│                                         │
│  Enter your API Key                     │
│  [ ________________________________ ]   │
│                                         │
│  [ Access Dashboard ]                   │
│                                         │
│  Don't have a key? Contact your         │
│  system administrator.                  │
└─────────────────────────────────────────┘
```

On success:
- Store tokens in AuthContext
- Redirect to `/dashboard`

---

### Step 4 — Route Guard Middleware (`src/middleware.ts`)

Next.js middleware runs on every request before the page renders.
This is the enforcement layer.

```typescript
// src/middleware.ts

import { NextResponse } from 'next/server';
import type { NextRequest } from 'next/server';

// Routes that only admins can access
const ADMIN_ONLY_ROUTES = [
  '/admin',              // catches /admin/*
  '/admin/dashboard',
  '/admin/tenants',
  '/admin/models',
  '/admin/pipeline',
  '/admin/monitoring',
  '/admin/config',
  '/admin/mlflow',
];

// Routes that only tenants can access
const TENANT_ONLY_ROUTES = [
  '/dashboard',
  '/upload',
  '/anomalies',
  '/reports',
  '/insights',
  '/copilot',
];

// Routes anyone can access without auth
const PUBLIC_ROUTES = [
  '/login',
  '/admin/login',
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Allow public routes through
  if (PUBLIC_ROUTES.some(r => pathname.startsWith(r))) {
    return NextResponse.next();
  }

  // Read token from cookie (set by AuthContext on login)
  const token = request.cookies.get('access_token')?.value;

  // No token at all → redirect to appropriate login
  if (!token) {
    if (pathname.startsWith('/admin')) {
      return NextResponse.redirect(new URL('/admin/login', request.url));
    }
    return NextResponse.redirect(new URL('/login', request.url));
  }

  // Decode token (just read payload — don't verify signature in middleware)
  // Verification happens in the API. Here we just check role for routing.
  const payload = JSON.parse(atob(token.split('.')[1]));
  const role = payload.role;

  // Tenant trying to access admin route → redirect to their dashboard
  if (ADMIN_ONLY_ROUTES.some(r => pathname.startsWith(r)) && role !== 'admin') {
    return NextResponse.redirect(new URL('/dashboard', request.url));
  }

  // Admin trying to access tenant route → redirect to admin dashboard
  if (TENANT_ONLY_ROUTES.some(r => pathname.startsWith(r)) && role !== 'tenant') {
    return NextResponse.redirect(new URL('/admin/dashboard', request.url));
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
};
```

---

### Step 5 — Two Separate Sidebars

**Admin Sidebar (`src/components/layout/AdminSidebar.tsx`):**
```
FinIntel AI — ADMIN CONSOLE
─────────────────────────────
📊  Dashboard (all tenants overview)
👥  Tenants
⚙️   Pipeline
🤖  Model Registry
📡  Model Monitoring
🔧  System Config
📈  MLflow Console
─────────────────────────────
⚙️   Settings
🔴  Logout
```

**Tenant Sidebar (`src/components/layout/TenantSidebar.tsx`):**
```
FinIntel AI
─────────────────────────────
📊  Dashboard
📤  Upload Data
🚨  Anomalies
📋  Reports
🔍  Insights
💬  AI Copilot
─────────────────────────────
⚙️   Settings
🔴  Logout
```

No admin items in the tenant sidebar. Not hidden — literally not in the component.

---

### Step 6 — Two Separate Layouts

```
src/app/admin/layout.tsx     → uses AdminSidebar, requires role="admin"
src/app/(tenant)/layout.tsx  → uses TenantSidebar, requires role="tenant"
```

Admin pages live under `src/app/admin/`.
Tenant pages live under `src/app/` (or `src/app/(tenant)/` route group).

---

### Step 7 — Axios Interceptor (Token Auto-Refresh)

The access token expires every 15 minutes. Handle this transparently:

```typescript
// src/services/api.ts

axiosInstance.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;

    // If 401 and we haven't already retried
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;

      try {
        // Get new access token using refresh token
        const refreshToken = localStorage.getItem('refresh_token');
        const response = await axios.post('/api/v1/auth/refresh',
          { refresh_token: refreshToken }
        );
        const newToken = response.data.data.access_token;

        // Store new token
        localStorage.setItem('access_token', newToken);

        // Retry original request with new token
        originalRequest.headers['Authorization'] = `Bearer ${newToken}`;
        return axiosInstance(originalRequest);

      } catch (refreshError) {
        // Refresh token also expired → force logout
        localStorage.clear();
        window.location.href = '/login';
        return Promise.reject(refreshError);
      }
    }
    return Promise.reject(error);
  }
);
```

---

## 4. 🔄 Integration Flow

```
ADMIN FLOW:
  Admin opens /admin/login
        ↓
  POST /api/v1/auth/admin/login { username, password }
        ↓
  JWT returned with role="admin"
        ↓
  Middleware allows /admin/* routes
  AdminSidebar renders
  All data queries show ALL tenants (no tenant_id filter)

TENANT FLOW:
  Tenant opens /login
        ↓
  POST /api/v1/auth/tenant/login { api_key }
        ↓
  JWT returned with role="tenant", sub=tenant_id
        ↓
  Middleware allows /dashboard, /upload, /anomalies etc.
  TenantSidebar renders (no admin items)
  Every data query automatically filtered by tenant_id from JWT
  Tenant CANNOT access /admin/* — middleware redirects them
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Trusting tenant_id from query params** — ALWAYS read tenant_id from the JWT token
   in the backend dependency; never from `?tenant_id=` in the URL — a tenant could
   change that value and see another tenant's data

2. **Using the same JWT secret for different environments** — dev, staging, prod must have
   different `JWT_SECRET_KEY` values; if they share a key, a dev token works in production

3. **Not locking the login form after failed attempts** — add a 2-second delay and
   max 5 attempts before a 15-minute lockout to prevent brute force on admin login

4. **Storing the raw API key in the DB** — always store a SHA-256 hash; the raw key
   is shown to the admin ONCE when creating a tenant, then never stored in plaintext

5. **Checking role only on the frontend** — the middleware redirect is UX convenience
   only; the REAL security is the `require_admin` / `require_tenant` dependency on
   every backend route; never rely solely on frontend hiding

---

## 6. ✅ Definition of Done (FIX-01)

**Backend:**
- [ ] `admins` table created with seed script working
- [ ] `POST /auth/admin/login` returns JWT with `role="admin"`
- [ ] `POST /auth/tenant/login` returns JWT with `role="tenant"`
- [ ] `POST /auth/refresh` issues new access token
- [ ] All admin routes return 403 when called with a tenant JWT
- [ ] All data routes return 403 when called with an admin JWT
- [ ] All data queries use `tenant_id` from JWT, never from request params
- [ ] Raw API key never stored in DB (SHA-256 hash only)

**Frontend:**
- [ ] `/admin/login` page works for admin credentials
- [ ] `/login` page works for tenant API key
- [ ] Admin sees AdminSidebar with NO tenant items
- [ ] Tenant sees TenantSidebar with NO admin items
- [ ] Tenant navigating to `/admin/dashboard` redirects to `/dashboard`
- [ ] Admin navigating to `/dashboard` redirects to `/admin/dashboard`
- [ ] Token auto-refresh works — user is not logged out after 15 minutes of inactivity
- [ ] Logout clears all tokens and redirects to correct login page


---
---


# ═══════════════════════════════════════════════════════════
# FIX-02 — PER-TENANT ML MODELS
# ═══════════════════════════════════════════════════════════

## 1. 🎯 Goal

Every tenant gets their own trained ML model based on their own data.
A bank's model is never used to score a retail shop's transactions. Ever.

```
Tenant A (Bank):
  artifacts/
    {tenant_a_id}/
      isolation_forest.joblib
      autoencoder.pt
      scaler.joblib
      model_metadata.json

Tenant B (Retail):
  artifacts/
    {tenant_b_id}/
      isolation_forest.joblib   ← completely different model
      autoencoder.pt
      scaler.joblib
      model_metadata.json

New Tenant C (no data yet):
  → uses shared foundation model until they have 1,000+ rows
```

---

## 2. 🧩 Backend Plan

### Step 1 — Model Storage Structure

Change all artifact paths from flat to per-tenant:

```
ml_training/
  artifacts/
    foundation/                    ← shared cold-start model
      isolation_forest.joblib
      scaler.joblib
      metadata.json
    {tenant_id_1}/
      isolation_forest.joblib
      autoencoder.pt
      lstm.pt
      scaler.joblib
      metadata.json               ← see Step 2
    {tenant_id_2}/
      isolation_forest.joblib
      ...
```

Add to `config.py`:
```python
MODEL_ARTIFACTS_BASE_PATH: str = "ml_training/artifacts"
FOUNDATION_MODEL_PATH: str = "ml_training/artifacts/foundation"
MIN_ROWS_FOR_TENANT_MODEL: int = 1000   # below this → use foundation model
```

Helper function used everywhere:
```python
def get_tenant_model_path(tenant_id: UUID, model_name: str) -> str:
    """
    Returns path to tenant-specific model.
    Caller must check if file exists — if not, use foundation model.
    """
    return f"{settings.MODEL_ARTIFACTS_BASE_PATH}/{tenant_id}/{model_name}.joblib"

def get_model_path(tenant_id: UUID, model_name: str) -> str:
    """
    Returns best available model path for this tenant.
    Uses tenant-specific if exists, falls back to foundation model.
    """
    tenant_path = get_tenant_model_path(tenant_id, model_name)
    if os.path.exists(tenant_path):
        return tenant_path
    foundation_path = f"{settings.FOUNDATION_MODEL_PATH}/{model_name}.joblib"
    if os.path.exists(foundation_path):
        return foundation_path
    return None   # no model available at all
```

---

### Step 2 — Model Metadata File

Every tenant's artifact folder has a `metadata.json`:

```json
{
  "tenant_id": "uuid",
  "model_name": "isolation_forest",
  "version": 3,
  "trained_at": "2026-03-18T10:00:00Z",
  "training_rows": 15420,
  "feature_columns": ["amount", "z_score", "deviation_ratio", ...],
  "metrics": {
    "precision": 0.87,
    "recall": 0.91,
    "f1": 0.89,
    "anomaly_rate_pct": 4.8
  },
  "mlflow_run_id": "abc123",
  "mlflow_experiment": "tenant-{tenant_id}",
  "is_foundation_model": false
}
```

This is created by the training script and read at load time.
It is also what populates the Model Registry page in the admin UI.

---

### Step 3 — Updated Training Scripts

#### `ml_training/train_isolation_forest.py`

Add `--tenant-id` argument:

```python
"""
Train Isolation Forest for a specific tenant.

Usage:
  python train_isolation_forest.py --tenant-id abc123-...
  python train_isolation_forest.py --foundation    # train shared foundation model
"""

import argparse
parser = argparse.ArgumentParser()
parser.add_argument("--tenant-id", type=str, help="Tenant UUID to train for")
parser.add_argument("--foundation", action="store_true",
                    help="Train shared foundation model")
args = parser.parse_args()

# Determine output path
if args.foundation:
    output_dir = settings.FOUNDATION_MODEL_PATH
    experiment_name = "foundation-model"
    # For foundation: use anonymized data from ALL tenants
    df = load_all_tenants_data_anonymized()
else:
    tenant_id = args.tenant_id
    output_dir = f"{settings.MODEL_ARTIFACTS_BASE_PATH}/{tenant_id}"
    experiment_name = f"tenant-{tenant_id}"
    # For tenant: use ONLY that tenant's data
    df = load_tenant_data(tenant_id)

    # Check minimum rows
    if len(df) < settings.MIN_ROWS_FOR_TENANT_MODEL:
        print(f"Only {len(df)} rows — minimum is {settings.MIN_ROWS_FOR_TENANT_MODEL}.")
        print("Foundation model will be used until more data is available.")
        sys.exit(0)   # not an error — just not enough data yet

# Create output directory
os.makedirs(output_dir, exist_ok=True)

# Set MLflow experiment per tenant
mlflow.set_experiment(experiment_name)

with mlflow.start_run():
    # ... existing training code ...

    # Save to tenant-specific path
    joblib.dump(model, f"{output_dir}/isolation_forest.joblib")
    joblib.dump(scaler, f"{output_dir}/scaler.joblib")

    # Save metadata
    metadata = {
        "tenant_id": str(tenant_id) if not args.foundation else None,
        "model_name": "isolation_forest",
        "trained_at": datetime.utcnow().isoformat(),
        "training_rows": len(df),
        "feature_columns": FEATURE_COLUMNS,
        "metrics": { "precision": ..., "recall": ..., "f1": ... },
        "mlflow_run_id": mlflow.active_run().info.run_id,
        "is_foundation_model": args.foundation,
    }
    with open(f"{output_dir}/isolation_forest_metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    print(f"Model saved to {output_dir}")
```

---

### Step 4 — Updated ML Tools (Per-Tenant Model Loading)

#### `tools/ml_tools/isolation_forest.py`

The tool no longer loads a single model at startup.
Instead it loads the correct model for the current request's tenant.

```python
class IsolationForestTool(ITool):
    name = "isolation_forest"
    description = "Unsupervised ML model trained on this tenant's transaction patterns."

    def __init__(self):
        # No model loaded at init — loaded per-tenant lazily
        self._model_cache: dict[str, tuple] = {}
        # Cache: { tenant_id_str: (model, scaler, metadata) }
        # This prevents reloading from disk on every single transaction

    def _load_model_for_tenant(self, tenant_id: UUID) -> tuple:
        """
        Load the best available model for this tenant.
        Uses in-memory cache — only hits disk on first call per tenant.
        """
        key = str(tenant_id)

        if key not in self._model_cache:
            model_path = get_model_path(tenant_id, "isolation_forest")
            scaler_path = get_model_path(tenant_id, "scaler")

            if model_path is None:
                # No model at all — return None, caller handles gracefully
                return None, None, None

            model  = joblib.load(model_path)
            scaler = joblib.load(scaler_path)

            # Load metadata
            metadata_path = model_path.replace(".joblib", "_metadata.json")
            with open(metadata_path) as f:
                metadata = json.load(f)

            self._model_cache[key] = (model, scaler, metadata)
            logger.info(f"Loaded IF model for tenant {key[:8]}... "
                        f"({'foundation' if metadata['is_foundation_model'] else 'tenant-specific'})")

        return self._model_cache[key]

    def invalidate_cache(self, tenant_id: UUID):
        """
        Call this after a new model is trained for a tenant.
        Forces next request to reload from disk.
        """
        self._model_cache.pop(str(tenant_id), None)

    def run(self, input_data: dict, tenant_id: UUID) -> ToolResult:
        """
        Note: tenant_id added to signature — required for per-tenant model loading.
        """
        model, scaler, metadata = self._load_model_for_tenant(tenant_id)

        if model is None:
            # Graceful fallback — no model available
            return ToolResult(
                score=0.5,
                is_anomaly=False,
                confidence=0.0,
                raw_output={"error": "no_model_available",
                            "message": "Model not yet trained. Score is neutral."}
            )

        # Verify feature columns match
        if input_data.keys() != set(metadata["feature_columns"]):
            logger.warning("Feature mismatch — using available features only")

        # Extract features in correct order
        X = np.array([[input_data.get(col, 0) for col in metadata["feature_columns"]]])

        # Scale
        X_scaled = scaler.transform(X)

        # Predict
        prediction     = model.predict(X_scaled)[0]       # 1 or -1
        decision_score = model.decision_function(X_scaled)[0]

        # Normalize to 0.0-1.0
        score = float(np.clip((-decision_score + 0.5), 0.0, 1.0))

        return ToolResult(
            score=score,
            is_anomaly=(prediction == -1),
            confidence=1.0 if not metadata["is_foundation_model"] else 0.6,
            raw_output={
                "decision_score": decision_score,
                "prediction": int(prediction),
                "model_type": "tenant_specific" if not metadata["is_foundation_model"]
                              else "foundation",
                "trained_on_rows": metadata["training_rows"],
            }
        )
```

---

### Step 5 — Update InvestigatorAgent to Pass tenant_id to Tools

The agent already has `tenant_id` in `AgentContext`. Pass it through to all tool calls:

```python
# In agents/investigator_agent.py

def _execute_tools(self, features: dict, tenant_id: UUID) -> dict:
    """Pass tenant_id to every tool so they load the correct model."""

    rule_result  = self.rule_tool.run(features)                    # stateless — no tenant needed
    stat_result  = self.stat_tool.run(features)                    # stateless — no tenant needed
    ml_result    = self.ml_tool.run(features, tenant_id=tenant_id) # loads tenant model
    ae_result    = self.ae_tool.run(features, tenant_id=tenant_id) # loads tenant model

    return { "rule": rule_result, "stat": stat_result,
             "ml": ml_result, "autoencoder": ae_result }
```

---

### Step 6 — Update ITool Interface

Add optional `tenant_id` to the interface so all tools are consistent:

```python
# core/interfaces/tool_interface.py

class ITool(ABC):
    name: str
    description: str

    @abstractmethod
    def run(self, input_data: dict, tenant_id: UUID | None = None) -> ToolResult:
        """
        tenant_id: Required for ML tools that load per-tenant models.
                   Ignored by stateless tools (rule engine, stat engine).
        """
```

---

### Step 7 — Automatic Retraining Trigger Per Tenant

In the Celery task that checks retraining triggers (F15/F23):

```python
# tasks/retraining_tasks.py

@app.task
def check_all_tenants_for_retraining():
    """
    Runs hourly. Checks every active tenant independently.
    Each tenant has their own threshold counter.
    """
    tenants = tenant_repo.get_all_active()

    for tenant in tenants:
        last_training_date = get_last_training_date(tenant.id)
        new_row_count = txn_repo.count_since(tenant.id, last_training_date)

        if new_row_count >= settings.MIN_ROWS_FOR_TENANT_MODEL:
            # Enough new data — trigger tenant-specific training
            retrain_tenant_models.delay(str(tenant.id))
            logger.info(f"Triggered retraining for tenant {tenant.id}: "
                        f"{new_row_count} new rows")

@app.task(bind=True, max_retries=3)
def retrain_tenant_models(self, tenant_id_str: str):
    """Train all models for a specific tenant."""
    tenant_id = UUID(tenant_id_str)

    try:
        # Run training scripts as subprocesses
        subprocess.run([
            "python", "ml_training/train_isolation_forest.py",
            "--tenant-id", tenant_id_str
        ], check=True)

        subprocess.run([
            "python", "ml_training/train_autoencoder.py",
            "--tenant-id", tenant_id_str
        ], check=True)

        # Invalidate in-memory model caches so next request uses new model
        isolation_forest_tool.invalidate_cache(tenant_id)
        autoencoder_tool.invalidate_cache(tenant_id)

        logger.info(f"Retraining complete for tenant {tenant_id}")

    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)  # retry in 5 minutes
```

---

### Step 8 — Model Status API (Used by Admin + Tenant)

```
GET /api/v1/models/status                    ← admin: sees ALL tenants
GET /api/v1/models/status/me                 ← tenant: sees only their status
```

**`GET /api/v1/models/status/me` response (tenant view):**
```json
{
  "tenant_id": "uuid",
  "models": {
    "isolation_forest": {
      "available": true,
      "type": "tenant_specific",
      "trained_at": "2026-03-18T10:00:00Z",
      "training_rows": 15420,
      "metrics": { "f1": 0.89 }
    },
    "autoencoder": {
      "available": true,
      "type": "tenant_specific",
      "trained_at": "2026-03-10T08:00:00Z",
      "training_rows": 15420
    }
  },
  "rows_since_last_training": 2341,
  "rows_until_next_training": 7659,
  "next_training_eta": "~3 weeks at current ingestion rate"
}
```

**`GET /api/v1/models/status` response (admin view):**
```json
{
  "tenants": [
    {
      "tenant_id": "uuid-A",
      "display_name": "Acme Bank",
      "model_type": "tenant_specific",
      "last_trained": "2026-03-18",
      "training_rows": 15420,
      "rows_since_training": 2341
    },
    {
      "tenant_id": "uuid-B",
      "display_name": "Retail Co",
      "model_type": "foundation",    ← using shared model (not enough data yet)
      "last_trained": null,
      "training_rows": 0,
      "rows_since_training": 450,
      "rows_until_own_model": 550    ← 1000 - 450
    }
  ]
}
```

---

## 3. 🎨 Frontend Plan

### Admin Model Registry Page (Updated)

```
src/app/admin/models/page.tsx
```

Replace the current "No registered models found" with a per-tenant model status table:

```
┌─────────────────────────────────────────────────────────────────────┐
│ Model Registry                                      [Refresh]        │
│─────────────────────────────────────────────────────────────────────│
│ Tenant          │ Model Type    │ IF Score │ AE Score │ Last Trained │
│─────────────────────────────────────────────────────────────────────│
│ Acme Bank       │ ✅ Own Model  │ F1: 0.89 │ F1: 0.91 │ 2026-03-18  │
│ Retail Co       │ ⚠️ Foundation  │    —     │    —     │ Never       │
│                 │ (450/1000 rows)│          │          │             │
│ Tech Startup    │ ✅ Own Model  │ F1: 0.84 │ F1: 0.87 │ 2026-03-10  │
│─────────────────────────────────────────────────────────────────────│
│ [Trigger Training for Selected]                                     │
└─────────────────────────────────────────────────────────────────────┘
```

Color coding:
- `✅ Own Model` → green (tenant has their own trained model)
- `⚠️ Foundation` → amber (using shared model — not ideal)
- `❌ No Model` → red (no model at all — scoring disabled)

Clicking a tenant row expands to show MLflow metrics and training history.

---

### Tenant Model Status (Small Widget on Tenant Dashboard)

Add a small card to the tenant's dashboard showing their model status:

```
┌────────────────────────────────────────┐
│ 🤖 Your AI Models                      │
│────────────────────────────────────────│
│ Isolation Forest  ✅ Trained           │
│ Autoencoder       ✅ Trained           │
│                                        │
│ Last trained: 5 days ago               │
│ 2,341 new transactions since training  │
│ Next auto-retrain in ~3 weeks          │
└────────────────────────────────────────┘
```

If using foundation model:
```
│ Isolation Forest  ⚠️ Shared model      │
│ 450 of 1,000 rows collected            │
│ ████████░░  45% to your own model      │
```

This gives tenants visibility into their model status without exposing any
other tenant's information.

---

## 4. 🔄 Integration Flow

```
TRAINING FLOW (per tenant):
  Celery Beat: hourly check
        ↓
  count new rows for each tenant
        ↓
  Tenant A has 10,000+ new rows → trigger retrain_tenant_models(tenant_a_id)
        ↓
  train_isolation_forest.py --tenant-id {tenant_a_id}
        ↓
  Model saved to artifacts/{tenant_a_id}/isolation_forest.joblib
  Metadata saved to artifacts/{tenant_a_id}/isolation_forest_metadata.json
  MLflow experiment "tenant-{tenant_a_id}" updated
        ↓
  isolation_forest_tool.invalidate_cache(tenant_a_id)
        ↓
  Next request for Tenant A uses new model

INFERENCE FLOW (per request):
  InvestigatorAgent.run(context) where context.tenant_id = Tenant_A_UUID
        ↓
  _execute_tools(features, tenant_id=Tenant_A_UUID)
        ↓
  IsolationForestTool._load_model_for_tenant(Tenant_A_UUID)
        ↓
  Check cache → miss → load artifacts/{tenant_a_id}/isolation_forest.joblib
  Cache it for future requests
        ↓
  Score against Tenant A's OWN model baseline
  Return ToolResult
```

---

## 5. ⚠️ Common Mistakes to Avoid

1. **Loading model from disk on every transaction** — use the in-memory cache keyed by
   `tenant_id`; disk reads are slow; only reload when `invalidate_cache()` is called
   after retraining

2. **Forgetting to invalidate the cache after retraining** — if you train a new model
   but don't call `invalidate_cache()`, every request will keep using the old cached model
   until the server restarts

3. **Training on other tenants' data** — the `load_tenant_data(tenant_id)` function must
   include a strict `WHERE tenant_id = :id` filter; double-check this — data leakage
   between tenants in training is a serious compliance issue

4. **Not handling the cold start case** — new tenants have zero data; if `get_model_path()`
   returns `None` and `run()` crashes instead of returning neutral score, every analysis
   request for new tenants will 500

5. **Storing model artifacts in the application DB** — keep `.joblib` files on the
   filesystem (or S3 in production); storing binary blobs in PostgreSQL is slow and
   inflates the DB size massively

---

## 6. ✅ Definition of Done (FIX-02)

**Model Storage:**
- [ ] `artifacts/{tenant_id}/` directory created for each tenant on first training
- [ ] `metadata.json` written alongside every model file
- [ ] Foundation model exists at `artifacts/foundation/`

**Training:**
- [ ] `--tenant-id` argument works: trains only on that tenant's data
- [ ] `--foundation` argument works: trains on anonymized cross-tenant data
- [ ] Training skips gracefully if tenant has < 1,000 rows
- [ ] MLflow creates separate experiment per tenant

**Inference:**
- [ ] `IsolationForestTool.run()` loads tenant-specific model if available
- [ ] Falls back to foundation model if tenant model not yet trained
- [ ] Returns neutral score (not crash) if neither model exists
- [ ] Model cache works: second request for same tenant does NOT reload from disk
- [ ] `invalidate_cache()` forces reload after retraining

**Auto-Retraining:**
- [ ] Celery task checks each tenant independently
- [ ] Retraining triggered when tenant reaches 10k new rows since last training
- [ ] Cache invalidated after successful retraining

**Admin UI:**
- [ ] Model Registry shows all tenants with their model status
- [ ] Foundation vs tenant-specific clearly distinguished
- [ ] Tenant's progress toward own model shown (e.g., 450/1000 rows)

**Tenant UI:**
- [ ] Model status card on tenant dashboard
- [ ] Shows foundation vs own model
- [ ] Shows progress bar if on foundation model
- [ ] No other tenant's model info visible
