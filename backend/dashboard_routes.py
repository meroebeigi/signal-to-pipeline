"""Read-only authorized dashboards and multi-brand comparisons."""
from datetime import date
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter,Depends,Query,Response
from backend import dashboard
from backend.auth_routes import token
from backend.crm_routes import run

Currency=Annotated[str | None,Query(pattern=r"^[A-Z]{3}$")]
Market=Annotated[str | None,Query(pattern=r"^[A-Z]{2}$")]


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}",tags=["Revenue Intelligence"],dependencies=[Depends(no_store)])
    @api.get("/brands/{brand_id}/dashboard")
    def summary(workspace_id: UUID,brand_id: UUID,start: date,end: date,currency: Currency=None,market: Market=None,access: str=Depends(token)):
        return run(dashboard.dashboard,dsn,access,workspace_id,brand_id,start,end,currency,market)
    @api.get("/dashboard/brands")
    def brands(workspace_id: UUID,start: date,end: date,currency: Currency=None,market: Market=None,access: str=Depends(token)):
        return run(dashboard.compare_brands,dsn,access,workspace_id,start,end,currency,market)
    return api
