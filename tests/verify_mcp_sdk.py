"""Independent official MCP SDK transport interoperability probe (test identity only)."""
import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from backend import mcp_routes
from backend.main import create_app

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"analysis/results/v2/mcp-integration"


async def main():
    app=create_app("")
    # Authentication and service calls are tested against native PostgreSQL separately.
    # This independent client checks real protocol negotiation and typed decoding.
    with patch.object(mcp_routes,"authenticate"),patch("backend.mcp_tools.auth.workspaces",return_value=[{"name":"Isolated SDK probe"}]):
        transport=httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport,headers={"Authorization":"Bearer structural-token"}) as http:
            async with streamable_http_client("http://testserver/mcp",http_client=http) as (read,write,_):
                async with ClientSession(read,write) as session:
                    initialized=await session.initialize()
                    tools=await session.list_tools()
                    successful=await session.call_tool("list_workspaces",{})
                    rejected=await session.call_tool("crm_search_accounts",{"workspace_id":"invalid"})
                    assert initialized.protocolVersion=="2025-11-25"
                    assert len(tools.tools)==20
                    assert successful.structuredContent=={"data":[{"name":"Isolated SDK probe"}]}
                    assert rejected.isError
                    report={"client":"official MCP Python SDK 1.26.0","negotiated_version":initialized.protocolVersion,
                            "tools_discovered":len(tools.tools),"typed_tool_call":"passed","invalid_arguments":"rejected",
                            "scope":"Real ASGI protocol with isolated identity and service fixture"}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"sdk-verification.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    asyncio.run(main())
