"""Verify the running local portfolio through real HTTP, with no credential output."""
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

import httpx
from backend.local_portfolio import CREDENTIALS

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"analysis/results/v2/local-delivery"
URL="http://127.0.0.1:8000"


def require(response,status):
    if response.status_code!=status:
        raise RuntimeError(f"Unexpected HTTP status {response.status_code} for {response.request.url.path}")
    return response.json() if response.content and "application/json" in response.headers.get("content-type","") else None


def rpc(client,method,params=None):
    response=client.post("/mcp",json={"jsonrpc":"2.0","id":1,"method":method,"params":params or {}},
                         headers={"Accept":"application/json, text/event-stream","MCP-Protocol-Version":"2025-11-25"})
    result=require(response,200)["result"]
    return result


def tool(client,name,args):
    result=rpc(client,"tools/call",{"name":name,"arguments":args})
    if result.get("isError"):
        raise RuntimeError(f"MCP tool failed: {name}")
    return result["structuredContent"]["data"]


def run():
    private=json.loads(CREDENTIALS.read_text(encoding="utf-8"))
    report={"scope":"Actual local HTTP and authenticated private benchmark serving","http":{}}
    with httpx.Client(base_url=URL,timeout=60,follow_redirects=False) as client:
        for route in ("/health/live","/health/ready","/crm/","/model-lab/","/crm/app.js","/model-lab/app.js","/docs","/openapi.json"):
            response=client.get(route)
            require(response,200)
            report["http"][route]=response.status_code
        ready=client.get("/health/ready").json()
        report["database"]={"server_version":ready["server_version"],"migration_count":ready["migration_count"]}
        report["unauthenticated_mcp"]=client.post("/mcp",json={"jsonrpc":"2.0","id":1,"method":"tools/list"}).status_code
        assert report["unauthenticated_mcp"]==401
        auth=require(client.post("/api/v2/auth/login",json=private),200)
        client.headers["Authorization"]="Bearer "+auth["access_token"]
        try:
            initialized=rpc(client,"initialize",{"protocolVersion":"2025-11-25","capabilities":{},
                                                  "clientInfo":{"name":"local-delivery-verifier","version":"1"}})
            assert initialized["protocolVersion"]=="2025-11-25"
            notice=client.post("/mcp",headers={"MCP-Protocol-Version":"2025-11-25"},
                               json={"jsonrpc":"2.0","method":"notifications/initialized"})
            require(notice,202)
            report["mcp"]={"protocol":initialized["protocolVersion"],"tools_discovered":len(rpc(client,"tools/list")["tools"])}
            assert report["mcp"]["tools_discovered"]==20
            workspaces=tool(client,"list_workspaces",{})
            benchmark=[w for w in workspaces if w["mode"]=="benchmark"]
            operational=[w for w in workspaces if w["mode"]=="operational"]
            assert len(benchmark)==7 and len(operational)==1
            report["workspaces"]={"benchmark":len(benchmark),"operational":len(operational)}
            work=operational[0]["id"]
            brand=tool(client,"list_brands",{"workspace_id":work})[0]["id"]
            scope={"workspace_id":work,"brand_id":brand}
            assert tool(client,"crm_search_accounts",scope)==[]
            dashboard=tool(client,"revenue_dashboard",{**scope,"start":"2018-01-01","end":"2018-12-31"})
            assert dashboard["state"]=="awaiting_source" and all(v is None for v in dashboard["metrics"].values())
            compat=tool(client,"compatibility_report",scope)
            assert compat["operational_prediction_count"]==0 and compat["authorizations"]["active"]==0
            report["operational"]={"accounts":0,"dashboard_state":dashboard["state"],"active_source_grants":0,"eligible_predictions":0}
            results=[]
            for w in benchmark:
                workspace=w["id"]
                catalog=tool(client,"model_list",{"workspace_id":workspace})
                for card in catalog["experiments"]:
                    if card["status"]!="evaluated":
                        results.append({"experiment":card["id"],"state":"withheld"})
                        continue
                    payload={"workspace_id":workspace,"experiment_id":card["id"],
                             "authorization_id":card["authorization_ids"][0],"model":card["default_model"],"sample_index":0,
                             "request_id":str(uuid5(NAMESPACE_URL,f"signal-to-pipeline/local-portfolio/{workspace}/{card['id']}/0"))}
                    result=tool(client,"model_predict",payload)
                    replay=tool(client,"model_predict",payload)
                    assert result["id"]==replay["id"]==payload["request_id"]
                    entry={"experiment":card["id"],"state":"verified","model":card["default_model"],
                           "output_kind":result["result"]["kind"],"idempotent_replay":True}
                    if card["explanations"]:
                        tool(client,"model_explain",{"workspace_id":workspace,"experiment_id":card["id"],
                                                    "explanation_id":card["explanations"][0]["id"]})
                        entry["explanation_verified"]=True
                    results.append(entry)
            report["research_experiments"]=results
            assert sum(r["state"]=="verified" for r in results)==11
            assert sum(r["state"]=="withheld" for r in results)==1
            report["mcp"]["prediction_replays"]=11
            report["mcp"]["withheld_experiments"]=1
        finally:
            require(client.post("/api/v2/auth/logout"),204)
            report["logout_verified"]=client.get("/api/v2/auth/me").status_code==401
            assert report["logout_verified"]
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"live-http-verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({key:value for key,value in report.items() if key!="research_experiments"},indent=2))


if __name__=="__main__":
    run()
