"""Authentication and workspace API routes."""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from backend import auth
from backend.database import DatabaseUnavailable

bearer = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    email: str=Field(min_length=1,max_length=254)
    password: str=Field(min_length=1,max_length=256)


class Session(BaseModel):
    access_token: str
    token_type: str
    expires_at: datetime


class Identity(BaseModel):
    user_id: UUID
    email: str


class Workspace(BaseModel):
    id: UUID
    organization_id: UUID
    organization_name: str
    name: str
    mode: str
    context_key: str
    role: str


class Brand(BaseModel):
    id: UUID
    name: str
    default_currency: str


class Permissions(BaseModel):
    workspace_id: UUID
    brand_id: UUID
    role: str
    can_read: bool
    can_write: bool
    can_review: bool


def unauthorized():
    return HTTPException(401,"Invalid credentials or session",headers={"WWW-Authenticate":"Bearer"})


def token(credentials: HTTPAuthorizationCredentials | None=Depends(bearer)):
    if credentials is None or credentials.scheme.lower()!="bearer":
        raise unauthorized()
    return credentials.credentials


def execute(operation,*args):
    try:
        return operation(*args)
    except auth.InvalidCredentials:
        raise unauthorized() from None
    except auth.Forbidden:
        raise HTTPException(403,"Workspace or brand unavailable") from None
    except DatabaseUnavailable:
        raise HTTPException(503,"Database unavailable or migrations incomplete") from None


def router(dsn):
    api=APIRouter(prefix="/api/v2",tags=["Authentication and workspaces"])

    @api.post("/auth/login",response_model=Session)
    def login(payload: LoginRequest,response: Response):
        response.headers["Cache-Control"]="no-store"
        try:
            return execute(auth.login,dsn,payload.email,payload.password)
        except ValueError:
            raise unauthorized() from None

    @api.post("/auth/logout",status_code=204)
    def logout(access_token: str=Depends(token)):
        execute(auth.logout,dsn,access_token)
        return Response(status_code=204,headers={"Cache-Control":"no-store"})

    @api.get("/auth/me",response_model=Identity)
    def me(response: Response,access_token: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        def identity():
            with auth.authenticated(dsn,access_token) as (_,actor):
                return actor
        return execute(identity)

    @api.get("/workspaces",response_model=list[Workspace])
    def list_workspaces(response: Response,access_token: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(auth.workspaces,dsn,access_token)

    @api.get("/workspaces/{workspace_id}",response_model=Workspace)
    def get_workspace(workspace_id: UUID,response: Response,access_token: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(auth.workspace_details,dsn,access_token,workspace_id)

    @api.get("/workspaces/{workspace_id}/brands",response_model=list[Brand])
    def list_brands(workspace_id: UUID,response: Response,access_token: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(auth.brands,dsn,access_token,workspace_id)

    @api.get("/workspaces/{workspace_id}/brands/{brand_id}/permissions",response_model=Permissions)
    def brand_permissions(workspace_id: UUID,brand_id: UUID,response: Response,access_token: str=Depends(token)):
        response.headers["Cache-Control"]="no-store"
        return execute(auth.permissions,dsn,access_token,workspace_id,brand_id)

    return api
