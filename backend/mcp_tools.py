"""MCP tools backed by the same scoped application services as the REST API."""
from dataclasses import dataclass
from datetime import date
from typing import Callable
from uuid import UUID

from pydantic import Field
from analysis.v2.eligibility import EligibilityError
from backend import (abm, auth, campaign_optimization, compatibility, crm, dashboard,
                     forecast_scenarios, model_routes, outreach, retention, workflows)
from backend import abm_routes, outreach_routes, retention_routes, workflow_routes
from backend.crm_routes import Strict


class Empty(Strict):
    pass


class Workspace(Strict):
    workspace_id: UUID


class Brand(Workspace):
    brand_id: UUID


class AccountSearch(Brand):
    query: str = Field(default="",max_length=150)
    limit: int = Field(default=30,ge=1,le=100)
    offset: int = Field(default=0,ge=0,le=10000)


class Period(Brand):
    start: date
    end: date
    currency: str | None=Field(default=None,pattern=r"^[A-Z]{3}$")
    market: str | None=Field(default=None,pattern=r"^[A-Z]{2}$")


class Market(Brand):
    currency: str | None=Field(default=None,pattern=r"^[A-Z]{3}$")
    market: str | None=Field(default=None,pattern=r"^[A-Z]{2}$")


class Prediction(Workspace,model_routes.RunRequest):
    experiment_id: str=Field(min_length=1,max_length=100)


class Explanation(Workspace):
    experiment_id: str=Field(min_length=1,max_length=100)
    explanation_id: str=Field(min_length=1,max_length=100)


class ICPDraft(Brand,abm_routes.Generate):
    pass


class OutreachDraft(Brand,outreach_routes.Generate):
    pass


class RetentionDraft(Brand,retention_routes.Generate):
    pass


class WorkflowDraft(Brand,workflow_routes.Generate):
    pass


class WorkflowPreview(Brand,workflow_routes.DryRun):
    version_id: UUID


class WorkflowHistory(Brand):
    version_id: UUID


def account_search(dsn,access,args):
    with crm.scope(dsn,access,args.workspace_id,args.brand_id) as (conn,_,__):
        grants=conn.execute("""SELECT id FROM stp.source_authorizations
            WHERE workspace_id=%s AND brand_id=%s""",(args.workspace_id,args.brand_id)).fetchall()
        allowed=[]
        for grant in grants:
            try:
                crm.source_for(conn,args.workspace_id,args.brand_id,grant["id"])
                allowed.append(grant["id"])
            except (auth.Forbidden,EligibilityError):
                continue
        if not allowed:
            return []
        return conn.execute("""SELECT id,name,domain,industry,employees,country_code
            FROM stp.accounts WHERE workspace_id=%s AND brand_id=%s AND archived_at IS NULL
            AND source_authorization_id=ANY(%s) AND (%s='' OR position(lower(%s) in lower(name))>0)
            ORDER BY name,id LIMIT %s OFFSET %s""",
            (args.workspace_id,args.brand_id,allowed,args.query,args.query,args.limit,args.offset)).fetchall()


def payload(args,model,extra=()):
    return model.model_validate(args.model_dump(exclude={"workspace_id","brand_id",*extra}))


def prediction(dsn,access,args):
    row=model_routes.run_prediction(dsn,access,args.workspace_id,args.experiment_id,
                                        payload(args,model_routes.RunRequest,("experiment_id",)))
    return {key:row[key] for key in ("id","experiment_id","model_name","model_version","input_scope","result")}


def scoped(operation,*fields):
    def invoke(dsn,access,args):
        return operation(dsn,access,args.workspace_id,args.brand_id,*(getattr(args,key) for key in fields))
    return invoke


def draft(operation,model):
    def invoke(dsn,access,args):
        return operation(dsn,access,args.workspace_id,args.brand_id,payload(args,model))
    return invoke


@dataclass(frozen=True)
class Tool:
    description: str
    input_model: type
    handler: Callable
    read_only: bool=True
    external: bool=False

    def metadata(self,name):
        return {"name":name,"description":self.description,"inputSchema":self.input_model.model_json_schema(),
                "annotations":{"readOnlyHint":self.read_only,"destructiveHint":False,
                               "idempotentHint":True,"openWorldHint":self.external}}


TOOLS={
    "list_workspaces":Tool("List the caller's authorized company and research workspaces.",Empty,
        lambda d,t,a:auth.workspaces(d,t)),
    "list_brands":Tool("List accessible active brands in a workspace.",Workspace,
        lambda d,t,a:auth.brands(d,t,a.workspace_id)),
    "crm_search_accounts":Tool("Search source-authorized active CRM accounts by company name; no contact data.",AccountSearch,account_search),
    "crm_list_sources":Tool("List current brand operational source grants.",Brand,
        lambda d,t,a:crm.list_view(d,t,a.workspace_id,a.brand_id,"sources")),
    "revenue_dashboard":Tool("Retrieve recorded source-gated funnel, sales and campaign metrics for a date range.",Period,
        scoped(dashboard.dashboard,"start","end","currency","market")),
    "campaign_overview":Tool("Retrieve aggregate campaign performance and optimization evidence.",Period,
        scoped(campaign_optimization.overview,"start","end","currency","market")),
    "customer_health":Tool("Retrieve observed subscription health priorities; descriptive signals.",Brand,scoped(retention.health)),
    "revenue_forecast":Tool("Retrieve recorded-value forecast scenarios in a selected currency and market.",Market,
        scoped(forecast_scenarios.forecasts,"currency","market")),
    "compatibility_report":Tool("Retrieve current brand source and model compatibility counts.",Brand,
        scoped(compatibility.brand_report)),
    "model_list":Tool("List authorized benchmark experiments, metrics, and compatible model candidates.",Workspace,
        lambda d,t,a:model_routes.list_experiments(d,t,a.workspace_id)),
    "model_predict":Tool("Record an authorized source-native research prediction using an evaluated observation or forecast origin. Uses a unique request ID; no arbitrary live features.",Prediction,prediction,False),
    "model_explain":Tool("Retrieve authorized historical model explanation examples.",Explanation,
        lambda d,t,a:model_routes.examples(d,t,a.workspace_id,a.experiment_id,a.explanation_id)),
    "icp_generate_draft":Tool("Create an AI ICP draft from approved aggregate evidence; requires explicit user-confirmed transfer. Human approval remains in the application.",ICPDraft,
        draft(abm.generate,abm_routes.Generate),False,True),
    "outreach_generate_draft":Tool("Create a permission-gated personalized draft for human review; requires explicit user-confirmed context transfer.",OutreachDraft,
        draft(outreach.generate,outreach_routes.Generate),False,True),
    "retention_generate_draft":Tool("Create a source-backed retention recommendation for human review; requires explicit user-confirmed context transfer.",RetentionDraft,
        draft(retention.generate,retention_routes.Generate),False,True),
    "workflow_configuration":Tool("Retrieve allowed workflow triggers, stages, channels and actions.",Brand,scoped(workflows.configuration)),
    "workflow_triggers":Tool("List eligible recorded triggers for a workflow preview.",Brand,scoped(workflows.triggers)),
    "workflow_generate_draft":Tool("Generate a validated workflow proposal for human review; requires explicit user-confirmed instruction transfer.",WorkflowDraft,
        draft(workflows.generate,workflow_routes.Generate),False,True),
    "workflow_dry_run":Tool("Record a side-effect-free workflow preview for an eligible trigger.",WorkflowPreview,
        lambda d,t,a:workflows.dry_run(d,t,a.workspace_id,a.brand_id,a.version_id,
                                       payload(a,workflow_routes.DryRun,("version_id",))),False),
    "workflow_run_history":Tool("Retrieve current source-eligible workflow preview history.",WorkflowHistory,
        scoped(workflows.runs,"version_id"))
}
