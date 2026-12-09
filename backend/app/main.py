"""FastAPI application entrypoint for CYRUS 2.0 Phase 1."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import (
    anomalies,
    audit,
    cases,
    evidence,
    graph,
    intelligence,
    investigation,
    reports,
)
from app.core.config import get_settings
from app.db.session import check_database_connection

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.evidence_vault_path.mkdir(parents=True, exist_ok=True)
    settings.reports_path.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0-phase3",
    description=(
        "AI-powered Digital Forensics and Intelligence Platform "
        "(Surakshit Bharat Innovation Challenge — BPR&D / CDTI Ghaziabad, MHA)"
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["System"])
def health_check():
    """Verify API and PostgreSQL readiness."""
    try:
        db_ok = check_database_connection()
    except Exception as exc:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "degraded",
                "database": "unreachable",
                "detail": str(exc),
            },
        )

    return {
        "status": "ok",
        "service": "CYRUS 2.0 Backend",
        "phase": "phase-3-intelligence-and-reports",
        "database": "connected" if db_ok else "unknown",
    }


app.include_router(cases.router, prefix=settings.API_V1_PREFIX)
app.include_router(evidence.router, prefix=settings.API_V1_PREFIX)
app.include_router(intelligence.router, prefix=settings.API_V1_PREFIX)
app.include_router(graph.router, prefix=settings.API_V1_PREFIX)
app.include_router(anomalies.router, prefix=settings.API_V1_PREFIX)
app.include_router(investigation.router, prefix=settings.API_V1_PREFIX)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
app.include_router(audit.router, prefix=settings.API_V1_PREFIX)
