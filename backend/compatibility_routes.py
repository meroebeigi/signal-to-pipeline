"""Authenticated compatibility monitor endpoint."""
from uuid import UUID
from fastapi import APIRouter, Depends, Response
from backend.auth_routes import token
from backend.crm_routes import run
from backend.compatibility import brand_report


def router(dsn):
    api = APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}", tags=["Compatibility"])

    @api.get("/compatibility")
    def compatibility(workspace_id: UUID, brand_id: UUID, response: Response, access: str = Depends(token)):
        response.headers["Cache-Control"] = "no-store"
        return run(brand_report, dsn, access, workspace_id, brand_id)

    return api
