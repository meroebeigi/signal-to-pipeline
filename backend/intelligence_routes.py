"""Authenticated customer health alerts and commercial scenario reporting."""
from typing import Annotated,Literal
from uuid import UUID
from fastapi import APIRouter,Depends,Query,Response
from pydantic import Field
from backend import forecast_scenarios,health_alerts
from backend.auth_routes import token
from backend.crm_routes import Strict,run

Currency=Annotated[str | None,Query(pattern=r"^[A-Z]{3}$")]
Market=Annotated[str | None,Query(pattern=r"^[A-Z]{2}$")]

class Review(Strict):
    state: Literal["reviewed","resolved"]
    reason: str=Field(min_length=1,max_length=500)


def no_store(response: Response): response.headers["Cache-Control"]="no-store"


def router(dsn):
    api=APIRouter(prefix="/api/v2/workspaces/{workspace_id}/brands/{brand_id}/intelligence",tags=["Churn and Forecasting"],dependencies=[Depends(no_store)])
    @api.get("/alerts")
    def alerts(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(health_alerts.alerts,dsn,access,workspace_id,brand_id)
    @api.post("/alerts/refresh")
    def refresh(workspace_id: UUID,brand_id: UUID,access: str=Depends(token)):
        return run(health_alerts.refresh,dsn,access,workspace_id,brand_id)
    @api.post("/alerts/{key}/review")
    def review(workspace_id: UUID,brand_id: UUID,key: UUID,payload: Review,access: str=Depends(token)):
        return run(health_alerts.review,dsn,access,workspace_id,brand_id,key,payload)
    @api.get("/forecasts")
    def forecasts(workspace_id: UUID,brand_id: UUID,currency: Currency=None,market: Market=None,access: str=Depends(token)):
        return run(forecast_scenarios.forecasts,dsn,access,workspace_id,brand_id,currency,market)
    return api
