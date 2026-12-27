"""Authenticated aggregate campaign optimization and internal review tasks."""
from datetime import date
from typing import Annotated,Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query,Response
from pydantic import Field
from backend import campaign_optimization as campaign,abm
from backend.auth_routes import token
from backend.crm_routes import Strict,run

Currency=Annotated[str | None,Query(pattern=r"^[A-Z]{3}$")]
Market=Annotated[str | None,Query(pattern=r"^[A-Z]{2}$")]

class Generate(Strict):
    request_id: UUID
    campaign_id: UUID
    start: date
    end: date
    currency: str | None=Field(default=None,pattern=r"^[A-Z]{3}$")
    market: str | None=Field(default=None,pattern=r"^[A-Z]{2}$")
    confirm_context_transfer: Literal[True]

class Review(Strict):
    decision: Literal["approved","rejected"]
    reason: str=Field(min_length=1,max_length=500)

class Finish(Strict):
    state: Literal["completed","cancelled"]


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/campaign-optimization",tags=["Campaign Optimization"],dependencies=[Depends(no_store)])
    @api.get("/configuration")
    def config(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        data=run(abm.configuration,dsn,access,workspace_id,brand_id)
        return {k:data[k] for k in ("provider","model")}
    @api.get("/overview")
    def overview(workspace_id: UUID,brand_id: UUID,start: date,end: date,currency: Currency=None,market: Market=None,access: str=Depends(token)):
        return run(campaign.overview,dsn,access,workspace_id,brand_id,start,end,currency,market)
    @api.get("/recommendations")
    def recommendations(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(campaign.recommendations,dsn,access,workspace_id,brand_id)
    @api.post("/recommendations")
    def generate(workspace_id: UUID,brand_id: UUID,payload: Generate,access: str=Depends(token)):
        return run(campaign.generate,dsn,access,workspace_id,brand_id,payload)
    @api.post("/recommendations/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return run(campaign.review,dsn,access,workspace_id,brand_id,key,payload)
    @api.post("/recommendations/{key}/finish")
    def finish(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Finish,access: str=Depends(token)):
        return run(campaign.finish,dsn,access,workspace_id,brand_id,key,payload)
    return api
