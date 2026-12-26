"""Authenticated Visual Workflow Studio API."""
from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Response
from pydantic import Field
from backend import workflows
from backend.auth_routes import token
from backend.crm_routes import Strict,run
from database.v2.contracts import WorkflowGraph

class Save(Strict):
    request_id: UUID
    name: str=Field(min_length=1,max_length=150)
    graph: WorkflowGraph
    previous_version_id: UUID | None=None

class Generate(Strict):
    request_id: UUID
    name: str=Field(min_length=1,max_length=150)
    source_authorization_id: UUID
    instruction: str=Field(min_length=10,max_length=1200)
    confirm_instruction_transfer: Literal[True]

class DryRun(Strict):
    request_id: UUID
    trigger_event_id: UUID

class Review(Strict):
    decision: Literal["approved","rejected"]


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/workflows",tags=["Workflow Studio"],dependencies=[Depends(no_store)])
    @api.get("/configuration")
    def configuration(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(workflows.configuration,dsn,access,workspace_id,brand_id)
    @api.get("/versions")
    def versions(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(workflows.versions,dsn,access,workspace_id,brand_id)
    @api.get("/triggers")
    def triggers(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(workflows.triggers,dsn,access,workspace_id,brand_id)
    @api.post("/versions")
    def save(workspace_id: UUID,brand_id: UUID,payload: Save,access: str=Depends(token)):
        return run(workflows.create,dsn,access,workspace_id,brand_id,payload)
    @api.post("/generate")
    def generate(workspace_id: UUID,brand_id: UUID,payload: Generate,access: str=Depends(token)):
        return run(workflows.generate,dsn,access,workspace_id,brand_id,payload)
    @api.get("/versions/{key}/runs")
    def runs(workspace_id: UUID,brand_id: UUID,key: UUID,access: str=Depends(token)):
        return run(workflows.runs,dsn,access,workspace_id,brand_id,key)
    @api.post("/versions/{key}/dry-run")
    def dry_run(workspace_id: UUID,brand_id: UUID,key: UUID,payload: DryRun,access: str=Depends(token)):
        return run(workflows.dry_run,dsn,access,workspace_id,brand_id,key,payload)
    @api.post("/versions/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return run(workflows.review,dsn,access,workspace_id,brand_id,key,payload)
    return api
