import time
import uuid
import warnings
from datetime import datetime
from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder

# Suppress known third-party library warnings to keep logs clean
warnings.filterwarnings("ignore", category=DeprecationWarning, module="scipy.linalg.basic")
warnings.filterwarnings("ignore", category=UserWarning, module="pydantic._internal._fields")
warnings.filterwarnings("ignore", category=DeprecationWarning, module="passlib.utils")

from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.api.dependencies import get_tenant_repo
from app.core.interfaces.repo_interface import ITenantRepo
from app.core.exceptions import LLMError, ValidationError, NotFoundError, ProcessingError, AuthError, BaseAppException
from app.domain.schemas.common import APIResponse, ErrorDetail, ResponseMeta
from app.api.v1 import auth, upload, pipeline, dashboard, anomalies, config, insights, reports, copilot, models, validation, monitoring, tenants

# ENH-01: Rate Limiting
limiter = Limiter(key_func=get_remote_address)
app = FastAPI(
    title="Financial Intelligence Engine",
    description="Agentic AI Anomaly Detection System",
    version="1.0.0",
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# GAP-04: CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000", 
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ENH-06: Environment Variable Validation on Startup
@app.on_event("startup")
async def startup_event():
    required_vars = ["OPENAI_API_KEY", "DATABASE_URL", "SECRET_KEY"]
    missing = [var for var in required_vars if not getattr(settings, var, None) or getattr(settings, var) == f"your_{var.lower()}_here"]
    if missing:
        critical_msg = f"CRITICAL STARTUP ERROR: Missing required environment variables: {', '.join(missing)}"
        print("=" * len(critical_msg))
        print(critical_msg)
        print("=" * len(critical_msg))
        # In production, we might want to sys.exit(1) here
    else:
        print("Environment validation successful. System starting...")

@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = str(process_time)
    return response

def create_error_response(code: str, message: str, request_id: str, details: dict = None, status_code: int = 500):
    error = ErrorDetail(code=code, message=message, details=details)
    meta = ResponseMeta(timestamp=datetime.now(), request_id=request_id)
    response_model = APIResponse(success=False, error=error, meta=meta)
    return JSONResponse(status_code=status_code, content=jsonable_encoder(response_model))

@app.exception_handler(BaseAppException)
async def app_exception_handler(request: Request, exc: BaseAppException):
    status_code = 500
    code = "INTERNAL_ERROR"
    if isinstance(exc, ValidationError):
        status_code = 422
        code = "VALIDATION_ERROR"
    elif isinstance(exc, NotFoundError):
        status_code = 404
        code = "NOT_FOUND"
    elif isinstance(exc, LLMError):
        status_code = 503
        code = "LLM_UNAVAILABLE"
    elif isinstance(exc, ProcessingError):
        status_code = 500
        code = "PROCESSING_ERROR"
    elif isinstance(exc, AuthError):
        status_code = 401
        code = "AUTH_ERROR"
    return create_error_response(code=code, message=exc.message, request_id=request.state.request_id, details=exc.details, status_code=status_code)

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return create_error_response(code="INTERNAL_ERROR", message="An unexpected error occurred.", request_id=request.state.request_id, status_code=500)

# Routes
app.include_router(auth.router, prefix=f"{settings.API_V1_STR}/auth", tags=["auth"])
app.include_router(upload.router, prefix=f"{settings.API_V1_STR}/upload", tags=["upload"])
app.include_router(pipeline.router, prefix=f"{settings.API_V1_STR}/pipeline", tags=["pipeline"])
app.include_router(dashboard.router, prefix=f"{settings.API_V1_STR}/dashboard", tags=["dashboard"])
app.include_router(anomalies.router, prefix=f"{settings.API_V1_STR}/anomalies", tags=["anomalies"])
app.include_router(config.router, prefix=f"{settings.API_V1_STR}/config", tags=["config"])
app.include_router(insights.router, prefix=f"{settings.API_V1_STR}/insights", tags=["insights"])
app.include_router(reports.router, prefix=f"{settings.API_V1_STR}/reports", tags=["reports"])
app.include_router(copilot.router, prefix=f"{settings.API_V1_STR}/copilot", tags=["copilot"])
app.include_router(models.router, prefix=f"{settings.API_V1_STR}/models", tags=["models"])
app.include_router(validation.router, prefix=f"{settings.API_V1_STR}/validation", tags=["validation"])
app.include_router(monitoring.router, prefix=f"{settings.API_V1_STR}/monitoring", tags=["monitoring"])
app.include_router(tenants.router, prefix=f"{settings.API_V1_STR}/tenants", tags=["tenants"])

@app.get("/")
async def root():
    from fastapi.responses import RedirectResponse
    return RedirectResponse(url="/docs")

@app.get("/health")
async def health_check(repo: ITenantRepo = Depends(get_tenant_repo)):
    return {"status": "healthy", "version": "1.0.0"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
