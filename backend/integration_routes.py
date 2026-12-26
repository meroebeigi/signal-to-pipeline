"""Authenticated CRM provider endpoints."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import Field
from backend.auth_routes import token
from backend.crm_routes import Strict, run
from backend import integrations, providers

class Discovery(Strict):
    request_id: UUID
    connection_id: UUID
    name: str = Field(min_length=2,max_length=150)
    location: str | None = Field(default=None,max_length=100)
    limit: int = Field(default=5,ge=1,le=10)

class Review(Strict):
    accept: bool

class Enrich(Strict):
    request_id: UUID
    connection_id: UUID
    account_id: UUID
    run_id: str | None = Field(default=None,max_length=200)


def invoke(operation,*args):
    try: return run(operation,*args)
    except providers.ProviderError as exc: raise HTTPException(502,str(exc)) from None


def no_store(response: Response):
    response.headers["Cache-Control"] = "no-store"

def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/integrations",tags=["Integrations"],dependencies=[Depends(no_store)])
    @api.get("/{resource}")
    def records(workspace_id: UUID,brand_id: UUID,resource: Literal["connections","candidates","enrichments"],access: str=Depends(token)):
        return invoke(integrations.view,dsn,access,workspace_id,brand_id,resource)
    @api.post("/discover")
    def discover(workspace_id: UUID,brand_id: UUID,payload: Discovery,access: str=Depends(token)):
        return invoke(integrations.discover,dsn,access,workspace_id,brand_id,payload)
    @api.post("/candidates/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return invoke(integrations.review,dsn,access,workspace_id,brand_id,key,payload)
    @api.post("/enrich")
    def enrich(workspace_id: UUID,brand_id: UUID,payload: Enrich,access: str=Depends(token)):
        return invoke(integrations.enrich,dsn,access,workspace_id,brand_id,payload)
    return api
