"""Authenticated, brand-scoped CRM REST endpoints."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from pydantic import BaseModel, ConfigDict, Field
from analysis.v2.eligibility import EligibilityError
from backend import crm, auth, reviewed_handoff
from backend.auth_routes import token, unauthorized
from backend.database import DatabaseUnavailable


class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)


class Account(Strict):
    request_id: UUID
    source_authorization_id: UUID
    name: str=Field(min_length=1,max_length=250)
    domain: str|None=Field(default=None,min_length=1,max_length=250)
    industry: str|None=Field(default=None,min_length=1,max_length=160)
    employees: int|None=Field(default=None,ge=0,le=2147483647)
    country_code: str|None=Field(default=None,pattern=r"^[A-Z]{2}$")


class Contact(Strict):
    request_id: UUID
    source_authorization_id: UUID
    account_id: UUID
    name: str|None=Field(default=None,min_length=1,max_length=250)
    email: str|None=Field(default=None,min_length=1,max_length=254)
    job_title: str|None=Field(default=None,min_length=1,max_length=160)


class Stage(Strict):
    request_id: UUID
    code: str=Field(min_length=1,max_length=50)
    name: str=Field(min_length=1,max_length=100)
    lifecycle: Literal["lead","trial","mql","sql","opportunity","customer","lost","nurture"]
    outcome: Literal["open","won","lost"]
    ordinal: int=Field(ge=0,le=10000)


class Opportunity(Strict):
    request_id: UUID
    source_authorization_id: UUID
    account_id: UUID
    contact_id: UUID|None=None
    stage_id: UUID
    owner_id: UUID|None=None
    currency: str=Field(pattern=r"^[A-Z]{3}$")
    expected_value_minor: int|None=Field(default=None,ge=0,le=9223372036854775807)


class Transition(Strict):
    request_id: UUID
    previous_stage_id: UUID
    next_stage_id: UUID
    reason: str=Field(min_length=1,max_length=500)
    won_value_minor: int|None=Field(default=None,ge=0,le=9223372036854775807)


class Handoff(Strict):
    request_id: UUID
    assigned_to: UUID
    team: Literal["sales","partnerships"]
    sla_minutes: int=Field(gt=0,le=43200)


class ReviewedHandoff(Handoff):
    approved_draft_id: UUID
    confirm_link: Literal[True]


class AccountImport(Strict):
    request_id: UUID
    source_authorization_id: UUID
    file_id: str=Field(min_length=1,max_length=150)
    file_sha256: str=Field(pattern=r"^[0-9a-f]{64}$")


class Decision(Strict):
    decision: Literal["accepted","rejected","cancelled"]
    reason: str=Field(min_length=1,max_length=500)


def run(operation,*args):
    try:
        return operation(*args)
    except auth.InvalidCredentials:
        raise unauthorized() from None
    except (auth.Forbidden,EligibilityError):
        raise HTTPException(403,"Scope or eligible source unavailable") from None
    except crm.Missing:
        raise HTTPException(404,"Record unavailable") from None
    except crm.Conflict as ex:
        raise HTTPException(409,str(ex)) from None
    except ValueError:
        raise HTTPException(422,"Command violates a reviewed data contract") from None
    except DatabaseUnavailable as ex:
        code=getattr(ex.__cause__,"sqlstate",None)
        if code in ("23503","23505","23514","23502"):
            raise HTTPException(409,"Record conflicts with an existing entity or data constraint") from None
        if code=="42501":
            raise HTTPException(403,"Scope or permissions unavailable") from None
        raise HTTPException(503,"Database unavailable or migrations incomplete") from None


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/crm",tags=["CRM"])
    @api.get("/{resource}")
    def records(workspace_id: UUID,brand_id: UUID,resource: Literal["accounts","contacts","opportunities","stages","handoffs","activity","history","sources","assignees"],
                response: Response,limit: int=Query(100,ge=1,le=200),offset: int=Query(0,ge=0),access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.list_view,dsn,access,workspace_id,brand_id,resource,limit,offset)

    @api.post("/imports/accounts",status_code=201)
    def import_accounts(workspace_id: UUID,brand_id: UUID,payload: AccountImport,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.import_accounts,dsn,access,workspace_id,brand_id,payload)

    @api.post("/stages",status_code=201)
    def stage(workspace_id: UUID,brand_id: UUID,payload: Stage,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.configure_stage,dsn,access,workspace_id,brand_id,payload)

    @api.post("/accounts",status_code=201)
    def account(workspace_id: UUID,brand_id: UUID,payload: Account,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.save_entity,dsn,access,workspace_id,brand_id,"accounts",payload)

    @api.put("/accounts/{record_id}")
    def edit_account(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: Account,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.save_entity,dsn,access,workspace_id,brand_id,"accounts",payload,record_id)

    @api.post("/contacts",status_code=201)
    def contact(workspace_id: UUID,brand_id: UUID,payload: Contact,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.save_entity,dsn,access,workspace_id,brand_id,"contacts",payload)

    @api.put("/contacts/{record_id}")
    def edit_contact(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: Contact,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.save_entity,dsn,access,workspace_id,brand_id,"contacts",payload,record_id)

    @api.post("/opportunities",status_code=201)
    def opportunity(workspace_id: UUID,brand_id: UUID,payload: Opportunity,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.open_opportunity,dsn,access,workspace_id,brand_id,payload)

    @api.post("/opportunities/{record_id}/transition")
    def transition(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: Transition,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.transition,dsn,access,workspace_id,brand_id,record_id,payload)

    @api.post("/opportunities/{record_id}/handoffs",status_code=201)
    def handoff(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: Handoff,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.request_handoff,dsn,access,workspace_id,brand_id,record_id,payload)

    @api.post("/opportunities/{record_id}/reviewed-handoffs",status_code=201)
    def reviewed_request(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: ReviewedHandoff,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(reviewed_handoff.request,dsn,access,workspace_id,brand_id,record_id,payload)

    @api.post("/handoffs/{record_id}/decision")
    def decision(workspace_id: UUID,brand_id: UUID,record_id: UUID,payload: Decision,response: Response,access: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return run(crm.decide_handoff,dsn,access,workspace_id,brand_id,record_id,payload)
    return api
