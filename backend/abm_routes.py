"""Authenticated ICP generation and ABM target review endpoints."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, Response
from pydantic import Field
from backend import abm
from backend.auth_routes import token
from backend.crm_routes import Strict, run

class Generate(Strict):
    request_id: UUID
    source_authorization_id: UUID
    confirm_aggregate_transfer: Literal[True]

class Approve(Strict):
    profile_key: UUID | None = None

class Decide(Strict):
    account_id: UUID
    decision: Literal["approved","rejected","archived"]
    rationale: str = Field(min_length=1,max_length=500)


def no_store(response: Response):
    response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/abm",tags=["ICP and ABM"],dependencies=[Depends(no_store)])
    @api.get("/configuration")
    def config(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(abm.configuration,dsn,access,workspace_id,brand_id)
    @api.get("/drafts")
    def drafts(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(abm.drafts,dsn,access,workspace_id,brand_id)
    @api.post("/drafts")
    def generate(workspace_id: UUID,brand_id: UUID,payload: Generate,access: str=Depends(token)):
        return run(abm.generate,dsn,access,workspace_id,brand_id,payload)
    @api.post("/drafts/{key}/approve")
    def approve(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Approve,access: str=Depends(token)):
        return run(abm.approve,dsn,access,workspace_id,brand_id,key,payload)
    @api.get("/profiles")
    def profiles(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(abm.profiles,dsn,access,workspace_id,brand_id)
    @api.get("/profiles/{key}/rank")
    def rank(workspace_id: UUID,brand_id: UUID,key: UUID,access: str=Depends(token)):
        return run(abm.rank,dsn,access,workspace_id,brand_id,key)
    @api.post("/profiles/{key}/targets")
    def decide(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Decide,access: str=Depends(token)):
        return run(abm.decide,dsn,access,workspace_id,brand_id,key,payload)
    return api
