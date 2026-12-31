import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from app.api.v1 import academic, assistant, auth, billing_admin, credentials, ecosystem, institutions, portals, results, students
from app.core.config import settings
from app.core.database import Base, engine
from app.core.rate_limit import RateLimitMiddleware
import app.models  # noqa: F401 - register all ORM models

logger = logging.getLogger(__name__)

# Columns added to EXISTING tables after initial deploy. create_all() never alters existing
# tables, so these must be added explicitly or queries on those tables fail (e.g. login).
_ADDITIVE_COLUMNS: list[tuple[str, str, str]] = [
    ("institution_memberships", "department_id", "VARCHAR(36)"),
    ("users", "country", "VARCHAR(100)"),
    ("subscription_plans", "institution_tier", "VARCHAR(30)"),
]


def _ensure_additive_columns() -> None:
    insp = inspect(engine)
    existing_tables = set(insp.get_table_names())
    for table, column, ddl_type in _ADDITIVE_COLUMNS:
        if table not in existing_tables:
            continue
        try:
            cols = {c["name"] for c in insp.get_columns(table)}
            if column not in cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))
                logger.warning("Schema auto-migration: added %s.%s", table, column)
        except Exception:
            logger.exception("Schema auto-migration failed for %s.%s", table, column)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.validate_production_settings()
    Base.metadata.create_all(bind=engine)
    _ensure_additive_columns()
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} Global Academic Records API",
    description=settings.APP_TAGLINE,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
    return response


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.APP_ENV}


@app.get(f"{settings.API_V1_PREFIX}/branding", tags=["System"])
def public_branding():
    return {
        "app_name": settings.APP_NAME,
        "tagline": settings.APP_TAGLINE,
        "primary_color": "#0F172A",
        "accent_color": "#2563EB",
        "supported_locales": ["en", "fr", "es", "ar", "pt", "de", "zh", "sw"],
    }


prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(institutions.router, prefix=prefix)
app.include_router(academic.router, prefix=prefix)
app.include_router(students.router, prefix=prefix)
app.include_router(results.router, prefix=prefix)
app.include_router(portals.router, prefix=prefix)
app.include_router(credentials.router, prefix=prefix)
app.include_router(billing_admin.router, prefix=prefix)
app.include_router(ecosystem.router, prefix=prefix)
app.include_router(assistant.router, prefix=prefix)
