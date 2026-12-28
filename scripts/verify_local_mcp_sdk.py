"""Optional official SDK verification against the real loopback portfolio server."""
import asyncio
import json
from pathlib import Path
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from backend.local_portfolio import CREDENTIALS

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"analysis/results/v2/local-delivery"
URL="http://127.0.0.1:8000"


async def main():
    private=json.loads(CREDENTIALS.read_text(encoding="utf-8"))
    async with httpx.AsyncClient(base_url=URL,timeout=60) as client:
        response=await client.post("/api/v2/auth/login",json=private)
        response.raise_for_status()
        client.headers["Authorization"]="Bearer "+response.json()["access_token"]
        try:
            async with streamable_http_client(URL+"/mcp",http_client=client) as (read,write,_):
                async with ClientSession(read,write) as session:
                    initialized=await session.initialize()
                    tools=await session.list_tools()
                    result=await session.call_tool("list_workspaces",{})
                    assert initialized.protocolVersion=="2025-11-25" and len(tools.tools)==20
                    assert len(result.structuredContent["data"])==8 and not result.isError
                    report={"client":"official MCP Python SDK 1.26.0","transport":"actual local HTTP",
                            "protocol":initialized.protocolVersion,"tools_discovered":len(tools.tools),
                            "authorized_workspaces":len(result.structuredContent["data"]),"status":"passed"}
        finally:
            logout=await client.post("/api/v2/auth/logout")
            assert logout.status_code==204
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"live-sdk-verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    asyncio.run(main())
