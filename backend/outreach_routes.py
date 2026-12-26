"""Authenticated outreach drafting, eligibility evidence and approval endpoints."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Response
from pydantic import Field,AwareDatetime
from backend import outreach,abm
from backend.auth_routes import token
from backend.crm_routes import Strict,run

Channel=Literal["email","linkedin","whatsapp","call"]

class Permission(Strict):
    request_id: UUID
    contact_id: UUID
    source_authorization_id: UUID
    channel: Channel
    state: Literal["eligible","unknown","suppressed","revoked"]
    evidence_ref: str=Field(min_length=3,max_length=300)
    expires_at: AwareDatetime | None=None

class Generate(Strict):
    request_id: UUID
    contact_id: UUID
    channel: Channel
    tone: Literal["professional","friendly","concise","consultative"]
    language: Literal["English","Danish","German","Swedish","French"]
    objective: Literal["introduction","meeting","follow-up","reactivation"]
    profile_id: UUID | None=None
    previous_draft_id: UUID | None=None
    interaction_id: UUID | None=None
    confirm_context_transfer: Literal[True]

class Edit(Strict):
    request_id: UUID
    body: str=Field(min_length=1,max_length=3000)

class Review(Strict):
    decision: Literal["approved","rejected"]
    reason: str=Field(min_length=1,max_length=500)


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/outreach",tags=["Outreach"],dependencies=[Depends(no_store)])
    @api.get("/configuration")
    def config(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        result=run(abm.configuration,dsn,access,workspace_id,brand_id)
        return {k:result[k] for k in ("provider","model")}
    @api.get("/permissions/{contact_id}")
    def permissions(workspace_id: UUID,brand_id: UUID,contact_id: UUID,access: str=Depends(token)):
        return run(outreach.permissions,dsn,access,workspace_id,brand_id,contact_id)
    @api.post("/permissions")
    def permission(workspace_id: UUID,brand_id: UUID,payload: Permission,access: str=Depends(token)):
        return run(outreach.record_permission,dsn,access,workspace_id,brand_id,payload)
    @api.get("/queue")
    def queue(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(outreach.queue,dsn,access,workspace_id,brand_id)
    @api.post("/drafts")
    def generate(workspace_id: UUID,brand_id: UUID,payload: Generate,access: str=Depends(token)):
        return run(outreach.generate,dsn,access,workspace_id,brand_id,payload)
    @api.post("/drafts/{key}/edit")
    def edit(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Edit,access: str=Depends(token)):
        return run(outreach.edit,dsn,access,workspace_id,brand_id,key,payload)
    @api.post("/drafts/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return run(outreach.review,dsn,access,workspace_id,brand_id,key,payload)
    return api
