"""MCP protocol, schema and authentication boundary tests."""
import json
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend import mcp_routes
from backend.main import create_app

HEADERS={"Authorization":"Bearer structural-token","Accept":"application/json, text/event-stream",
         "MCP-Protocol-Version":"2025-11-25"}


def rpc(client,method,params=None,headers=None,identifier=1):
    return client.post("/mcp",headers=HEADERS if headers is None else headers,
                       json={"jsonrpc":"2.0","id":identifier,"method":method,"params":params or {}})


def call(client,headers,name,arguments):
    response=rpc(client,"tools/call",{"name":name,"arguments":arguments},headers)
    if response.status_code!=200:
        raise AssertionError(response.text)
    return response.json()["result"]


class MCPProtocolTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(create_app(""))
        self.auth=patch.object(mcp_routes,"authenticate")
        self.auth.start()
        self.addCleanup(self.auth.stop)

    def test_initialization_and_tools_discovery(self):
        response=rpc(self.client,"initialize",{"protocolVersion":"2025-11-25","capabilities":{},
                                               "clientInfo":{"name":"test-client","version":"1"}})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()["result"]["protocolVersion"],"2025-11-25")
        self.assertEqual(response.json()["result"]["capabilities"],{"tools":{"listChanged":False}})
        notice=self.client.post("/mcp",headers=HEADERS,json={"jsonrpc":"2.0","method":"notifications/initialized"})
        self.assertEqual(notice.status_code,202)
        self.assertEqual(notice.content,b"")
        self.assertEqual(rpc(self.client,"ping").json()["result"],{})
        tools=rpc(self.client,"tools/list").json()["result"]["tools"]
        self.assertEqual(len(tools),20)
        self.assertTrue(all(tool["inputSchema"]["additionalProperties"] is False for tool in tools))
        self.assertFalse(any("approve" in tool["name"] or "dispatch" in tool["name"] for tool in tools))
        self.assertTrue(next(t for t in tools if t["name"]=="workflow_generate_draft")["annotations"]["openWorldHint"])

    def test_origin_auth_and_transport(self):
        self.assertEqual(rpc(self.client,"tools/list",headers={}).status_code,401)
        self.assertEqual(rpc(self.client,"tools/list",headers={**HEADERS,"Origin":"https://untrusted.invalid"}).status_code,403)
        self.assertEqual(rpc(self.client,"tools/list",headers={**HEADERS,"MCP-Protocol-Version":"unknown"}).status_code,400)
        self.assertEqual(self.client.get("/mcp",headers=HEADERS).status_code,405)
        self.assertEqual(self.client.delete("/mcp",headers=HEADERS).status_code,405)
        self.assertEqual(self.client.post("/mcp",headers=HEADERS,content="x").status_code,415)
        self.assertEqual(rpc(self.client,"tools/list",headers={**HEADERS,"Accept":"text/event-stream"}).status_code,406)
        self.assertEqual(self.client.post("/mcp",headers={**HEADERS,"Content-Type":"application/json"},content="{").json()["error"]["code"],-32700)
        self.assertEqual(self.client.post("/mcp",headers={**HEADERS,"Content-Type":"application/json"},content="x"*65537).status_code,413)

    def test_schema_unknown_tools_and_legacy_results(self):
        invalid=call(self.client,HEADERS,"crm_search_accounts",{"workspace_id":"bad","extra":"data"})
        self.assertTrue(invalid["isError"])
        unknown=rpc(self.client,"tools/call",{"name":"send_email","arguments":{}})
        self.assertEqual(unknown.json()["error"]["code"],-32602)
        self.assertEqual(rpc(self.client,"unknown").json()["error"]["code"],-32601)
        with patch("backend.mcp_tools.auth.workspaces",return_value=[{"name":"Test"}]):
            result=call(self.client,HEADERS,"list_workspaces",{})
            self.assertEqual(result["structuredContent"],{"data":[{"name":"Test"}]})
            self.assertEqual(json.loads(result["content"][0]["text"]),result["structuredContent"])
            legacy=call(self.client,{**HEADERS,"MCP-Protocol-Version":"2025-03-26"},"list_workspaces",{})
            self.assertNotIn("structuredContent",legacy)

    def test_confirmation_must_be_boolean_true(self):
        from uuid import uuid4
        args={k:str(uuid4()) for k in ("workspace_id","brand_id","request_id","source_authorization_id")}
        args.update(name="Draft",instruction="Create a reviewed workflow",confirm_instruction_transfer=1)
        with patch("backend.mcp_tools.workflows.generate") as provider:
            self.assertTrue(call(self.client,HEADERS,"workflow_generate_draft",args)["isError"])
            provider.assert_not_called()
