"""FastAPI foundation with authenticated workspace access."""
from pathlib import Path
import json

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel

from backend.database import configured_dsn, readiness, read_sources, DatabaseUnavailable
from backend.auth_routes import router as auth_router
from backend.crm_routes import router as crm_router
from backend.model_routes import router as model_router
from backend.integration_routes import router as integration_router
from backend.abm_routes import router as abm_router
from backend.outreach_routes import router as outreach_router
from backend.retention_routes import router as retention_router
from backend.workflow_routes import router as workflow_router
from backend.dashboard_routes import router as dashboard_router
from backend.intelligence_routes import router as intelligence_router
from backend.campaign_routes import router as campaign_router
from backend.compatibility_routes import router as compatibility_router
from backend.mcp_routes import router as mcp_router
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]


class Health(BaseModel):
    status: str
    service: str


class Readiness(BaseModel):
    status: str
    database: str
    server_version: int
    migration_count: int


class HistoricalSource(BaseModel):
    source_id: str
    mode: str
    context_key: str
    eligibility: str
    publisher: str
    source_uri: str
    license_terms: str


def unavailable():
    return HTTPException(status_code=503, detail="Database unavailable or migrations incomplete")


def create_app(database_url=None):
    api = FastAPI(title="Signal to Pipeline API", version="2.0.0",
                  description="Phase 3 foundation: health, research metadata, authentication and company workspaces.")
    dsn = database_url if database_url is not None else configured_dsn()

    @api.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        if request.url.path == "/api/v2/auth/login":
            return JSONResponse(status_code=422, content={"detail":"Invalid login request"})
        return await request_validation_exception_handler(request,error)

    @api.get("/health/live", response_model=Health, tags=["Health"])
    def liveness():
        return {"status": "ok", "service": "signal-to-pipeline"}

    @api.get("/health/ready", response_model=Readiness, tags=["Health"])
    def ready():
        try:
            return readiness(dsn)
        except DatabaseUnavailable:
            raise unavailable() from None

    @api.get("/api/v2/research/sources", response_model=list[HistoricalSource], tags=["Research"])
    def sources():
        try:
            readiness(dsn)
            return read_sources(dsn)
        except DatabaseUnavailable:
            raise unavailable() from None

    @api.get("/api/v2/contracts/schema", tags=["Contracts"])
    def schema():
        return json.loads((ROOT / "database/v2/data-contracts-v2.schema.json").read_text(encoding="utf-8"))

    api.include_router(auth_router(dsn))
    api.include_router(crm_router(dsn))
    api.include_router(model_router(dsn))
    api.include_router(integration_router(dsn))
    api.include_router(abm_router(dsn))
    api.include_router(outreach_router(dsn))
    api.include_router(retention_router(dsn))
    api.include_router(workflow_router(dsn))
    api.include_router(dashboard_router(dsn))
    api.include_router(intelligence_router(dsn))
    api.include_router(campaign_router(dsn))
    api.include_router(compatibility_router(dsn))
    api.include_router(mcp_router(dsn))
    @api.get("/prototype/", include_in_schema=False)
    def workspace_entry():
        return FileResponse(ROOT / "prototype/index.html")

    @api.get("/prototype/core-mvp/", include_in_schema=False)
    def core_mvp_walkthrough():
        return FileResponse(ROOT / "prototype/core-mvp.html")

    api.mount("/crm",StaticFiles(directory=ROOT/"frontend/crm",html=True),name="crm")
    api.mount("/model-lab",StaticFiles(directory=ROOT/"frontend/model-lab",html=True),name="model-lab")
    return api


app = create_app()
