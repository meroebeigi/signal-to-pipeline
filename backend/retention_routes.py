"""Authenticated customer evidence and retention recommendation endpoints."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Response
from pydantic import AwareDatetime,Field
from backend import customer_evidence as ce,retention,abm
from backend.auth_routes import token
from backend.crm_routes import Strict,run

class Activity(Strict):
    request_id: UUID
    source_authorization_id: UUID
    account_id: UUID
    contact_id: UUID
    event_type: Literal["meeting_held","email_reply","call_completed","support_request","check_in_completed","outreach_recorded"]
    occurred_at: AwareDatetime
    evidence_ref: str=Field(min_length=3,max_length=300)

class Subscription(Strict):
    request_id: UUID
    subscription_id: UUID | None=None
    source_authorization_id: UUID
    account_id: UUID
    external_key: str=Field(min_length=1,max_length=150)
    state: Literal["trial","active","paused","cancelled","expired"]
    event_type: Literal["trial_started","activated","renewed","paused","cancelled","expired","reactivated","plan_changed"]
    started_at: AwareDatetime
    occurred_at: AwareDatetime
    evidence_ref: str=Field(min_length=3,max_length=300)

class Generate(Strict):
    request_id: UUID
    subscription_id: UUID
    confirm_context_transfer: Literal[True]

class Review(Strict):
    decision: Literal["approved","rejected"]
    reason: str=Field(min_length=1,max_length=500)


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/customer-success",tags=["Customer success"],dependencies=[Depends(no_store)])
    @api.get("/configuration")
    def config(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        data=run(abm.configuration,dsn,access,workspace_id,brand_id)
        return {k:data[k] for k in ("provider","model")}
    @api.get("/interactions/{contact_id}")
    def interactions(workspace_id: UUID,brand_id: UUID,contact_id: UUID,access: str=Depends(token)):
        return run(ce.interactions,dsn,access,workspace_id,brand_id,contact_id)
    @api.post("/interactions")
    def activity(workspace_id: UUID,brand_id: UUID,payload: Activity,access: str=Depends(token)):
        return run(ce.record_activity,dsn,access,workspace_id,brand_id,payload)
    @api.get("/health")
    def health(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(retention.health,dsn,access,workspace_id,brand_id)
    @api.post("/subscriptions")
    def subscription(workspace_id: UUID,brand_id: UUID,payload: Subscription,access: str=Depends(token)):
        return run(ce.record_subscription,dsn,access,workspace_id,brand_id,payload)
    @api.get("/recommendations")
    def recommendations(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(retention.suggestions,dsn,access,workspace_id,brand_id)
    @api.post("/recommendations")
    def generate(workspace_id: UUID,brand_id: UUID,payload: Generate,access: str=Depends(token)):
        return run(retention.generate,dsn,access,workspace_id,brand_id,payload)
    @api.post("/recommendations/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return run(retention.review,dsn,access,workspace_id,brand_id,key,payload)
    return api
