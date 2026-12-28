"""Authenticated, stateless MCP Streamable HTTP JSON transport (2025 lifecycle)."""
import json
import os

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from analysis.v2.eligibility import EligibilityError
from backend import auth, crm, research_models, ai_icp, providers
from backend.auth_routes import unauthorized
from backend.database import DatabaseUnavailable
from backend.mcp_tools import TOOLS

PROTOCOLS=("2025-11-25","2025-06-18","2025-03-26")
MAX_BYTES=65536
HEADERS={"Cache-Control":"no-store"}
SERVER={"name":"signal-to-pipeline","version":"2.0.0"}


def reply(identifier,result=None,error=None,status=200):
    body={"jsonrpc":"2.0","id":identifier}
    body["error" if error else "result"]=error if error else result
    return JSONResponse(body,status_code=status,headers=HEADERS)


def rpc_error(identifier,code,message,status=200):
    return reply(identifier,error={"code":code,"message":message},status=status)


def tool_result(value=None,error=None,version=PROTOCOLS[0]):
    if error:
        return {"content":[{"type":"text","text":error}],"isError":True}
    data={"data":jsonable_encoder(value)}
    result={"content":[{"type":"text","text":json.dumps(data,ensure_ascii=False,allow_nan=False)}],"isError":False}
    if version!="2025-03-26":
        result["structuredContent"]=data
    return result


def authenticate(dsn,access):
    with auth.authenticated(dsn,access):
        pass


def transport_auth(request):
    origins={item.strip() for item in os.environ.get("STP_MCP_ALLOWED_ORIGINS","").split(",") if item.strip()}
    if request.headers.get("origin") is not None and request.headers["origin"] not in origins:
        raise HTTPException(403,"MCP request origin denied",headers=HEADERS)
    header=request.headers.get("authorization","")
    scheme,_,access=header.partition(" ")
    if scheme.lower()!="bearer" or not access:
        raise unauthorized()
    return access


def dispatch(dsn,access,message,version):
    identifier=message.get("id")
    method=message["method"]
    params=message.get("params",{})
    if not isinstance(params,dict):
        return rpc_error(identifier,-32602,"Invalid parameters")
    if method=="initialize":
        if (not isinstance(params.get("protocolVersion"),str) or not isinstance(params.get("capabilities"),dict)
                or not isinstance(params.get("clientInfo"),dict)):
            return rpc_error(identifier,-32602,"Invalid initialization parameters")
        negotiated=params["protocolVersion"] if params["protocolVersion"] in PROTOCOLS else PROTOCOLS[0]
        return reply(identifier,{"protocolVersion":negotiated,"capabilities":{"tools":{"listChanged":False}},
             "serverInfo":SERVER,"instructions":"Use explicit workspace and brand scope. Draft tools require actual user confirmation; human review stays in the application."})
    if method=="ping":
        return reply(identifier,{})
    if method=="tools/list":
        if params.get("cursor") is not None:
            return rpc_error(identifier,-32602,"Invalid cursor")
        return reply(identifier,{"tools":[tool.metadata(name) for name,tool in TOOLS.items()]})
    if method!="tools/call":
        return rpc_error(identifier,-32601,"Method not found")
    name=params.get("name")
    if not isinstance(name,str) or name not in TOOLS:
        return rpc_error(identifier,-32602,"Unknown tool")
    arguments=params.get("arguments",{})
    if not isinstance(arguments,dict):
        return rpc_error(identifier,-32602,"Invalid tool arguments")
    spec=TOOLS[name]
    try:
        if spec.external and any(arguments.get(key) is not True for key in spec.input_model.model_fields if key.startswith("confirm_")):
            return reply(identifier,tool_result(error="Explicit user-confirmed transfer is required"))
        args=spec.input_model.model_validate(arguments)
        value=spec.handler(dsn,access,args)
        result=tool_result(value,version=version)
    except ValidationError:
        result=tool_result(error="Invalid tool arguments; inspect the tool input schema")
    except (auth.Forbidden,EligibilityError):
        result=tool_result(error="Workspace, role or eligible source unavailable")
    except auth.InvalidCredentials:
        raise unauthorized() from None
    except crm.Missing:
        result=tool_result(error="Scoped record unavailable")
    except (crm.Conflict,research_models.Incompatible):
        result=tool_result(error="Command conflicts with current evidence or reviewed model contract")
    except (DatabaseUnavailable,FileNotFoundError):
        result=tool_result(error="Database or local research evidence unavailable")
    except (ai_icp.AIError,providers.ProviderError):
        result=tool_result(error="Provider unavailable")
    except ValueError:
        result=tool_result(error="Command violates a reviewed data contract")
    except (OSError,KeyError,TypeError,AttributeError):
        result=tool_result(error="Tool evidence or response unavailable")
    return reply(identifier,result)


def router(dsn):
    api=APIRouter(tags=["MCP"])

    @api.get("/mcp",include_in_schema=False)
    @api.delete("/mcp",include_in_schema=False)
    @api.post("/mcp")
    async def mcp(request: Request):
        access=transport_auth(request)
        try:
            await run_in_threadpool(authenticate,dsn,access)
        except auth.InvalidCredentials:
            raise unauthorized() from None
        except DatabaseUnavailable:
            raise HTTPException(503,"MCP database unavailable",headers=HEADERS) from None
        if request.method!="POST":
            return Response(status_code=405,headers={**HEADERS,"Allow":"POST"})
        version=request.headers.get("mcp-protocol-version","2025-03-26")
        if version not in PROTOCOLS:
            return rpc_error(None,-32600,"Unsupported MCP protocol version",400)
        if request.headers.get("content-type","").split(";",1)[0].strip().lower()!="application/json":
            return rpc_error(None,-32600,"Content-Type must be application/json",415)
        accept=request.headers.get("accept","*/*").lower()
        if "application/json" not in accept and "*/*" not in accept and "application/*" not in accept:
            return rpc_error(None,-32600,"Client must accept JSON responses",406)
        body=bytearray()
        async for part in request.stream():
            if len(body)+len(part)>MAX_BYTES:
                return rpc_error(None,-32600,"Request exceeds MCP size limit",413)
            body.extend(part)
        try:
            message=json.loads(body)
        except (ValueError,UnicodeDecodeError):
            return rpc_error(None,-32700,"Parse error",400)
        if not isinstance(message,dict) or message.get("jsonrpc")!="2.0" or not isinstance(message.get("method"),str):
            return rpc_error(None,-32600,"Invalid JSON-RPC request",400)
        if "id" not in message:
            if message["method"].startswith("notifications/"):
                return Response(status_code=202,headers=HEADERS)
            return rpc_error(None,-32600,"Request ID required",400)
        identifier=message["id"]
        if type(identifier) not in (str,int):
            return rpc_error(None,-32600,"Invalid request ID",400)
        return await run_in_threadpool(dispatch,dsn,access,message,version)

    return api
