# Phase 6 — MCP server integration before public deployment

The Model Context Protocol (MCP) endpoint makes the existing Signal to Pipeline services available to compatible AI agents. It is an additional milestone between safeguard verification and deployment, and is implemented directly in the FastAPI application.

## 1. Architecture and transport

The server implements the 2025 MCP lifecycle using stateless Streamable HTTP at `POST /mcp`, negotiating 2025-11-25, 2025-06-18 or 2025-03-26. It supports initialization, notifications, ping, tool discovery and tool calls through JSON-RPC 2.0. The newest supported versions return both machine-readable structured results and text fallback. The server responds with 405 to GET/DELETE because it has no persistent stream or session lifecycle.

```mermaid
flowchart LR
    Client["MCP-compatible AI agent"] -->|"Bearer session + JSON-RPC"| MCP["FastAPI /mcp"]
    MCP --> Auth["Session + tool schema checks"]
    Auth --> CRM["Scoped CRM / revenue"]
    Auth --> Model["Research Model Lab"]
    Auth --> Workflow["AI draft / workflow preview"]
    CRM --> DB[("PostgreSQL + RLS")]
    Model --> DB
    Model --> Evidence["Audited local model / source evidence"]
    Workflow --> DB
    Workflow -->|"Explicit transfer confirmation"| AI["Configured AI provider"]
    Workflow --> Review["Human review in application"]
```

The implementation uses the existing FastAPI, Pydantic and PostgreSQL stack without an additional production dependency. It was independently checked with the official Python MCP client SDK. The server's fixed tool registry contains 20 operations, each with a generated input JSON schema and MCP annotations.

## 2. Tool catalog

| Group | Tool names | Function |
|---|---|---|
| Workspace and CRM (4) | list_workspaces, list_brands, crm_search_accounts, crm_list_sources | Locate authorized workspaces, active brands, source-gated accounts and grants |
| Revenue intelligence (5) | revenue_dashboard, campaign_overview, customer_health, revenue_forecast, compatibility_report | Recorded metrics, descriptive retention, forecast scenarios and source/model readiness |
| Predictive research (3) | model_list, model_predict, model_explain | List authorized benchmark experiments, record an evaluated source-native prediction, inspect compatible explanations |
| AI drafts (4) | icp_generate_draft, outreach_generate_draft, retention_generate_draft, workflow_generate_draft | Generate bounded proposals with user-confirmed transfer; human review follows in the existing application |
| Workflow Studio (4) | workflow_configuration, workflow_triggers, workflow_dry_run, workflow_run_history | Inspect allowed operations and eligible trigger evidence, run a side-effect-free preview and inspect authorized history |

14 tools are read-only and six tools can record a prediction, proposal or dry-run trace. Mutating tools use their existing request IDs for idempotent retries. Four AI draft tools may transfer the explicitly confirmed, limited context to the configured AI provider. The MCP registry contains no tools that approve or send outreach, change channel permission, activate a workflow, install a model, authorize a dataset, execute arbitrary SQL or call arbitrary URLs.

## 3. Authentication and safeguards

Every request, including discovery, is authenticated using the existing revocable application session bearer token. Every tool then reuses the service-level workspace, brand, role, source and model checks. Credentials and private provider keys stay in the application environment. Token or actor IDs in tool arguments are rejected by the strict schema. Members of one workspace cannot read or modify another workspace through MCP.

The transport rejects an unapproved Origin header, unsupported protocol versions, oversized bodies above 64 KiB, malformed JSON-RPC, unsupported content types and client response types. Browser origins are denied by default; a deployment operator can set `STP_MCP_ALLOWED_ORIGINS` to an explicit comma-separated list when needed. Requests without Origin are supported for trusted native clients using their own bearer token. Authentication errors return HTTP 401, while tool execution errors give controlled MCP error results without returning credentials or exception details.

CRM account lookup rechecks source authorization, uses parameterized search, bounds pagination and returns company-level fields only. Workflow trigger selection now checks the related account's source authority in addition to the event source; revoked-source preview history remains withheld. The research model tools work only in the authorized benchmark environment, using reviewed source-native inputs and verified artifact evidence. Model predictions remain research records. AI tools require a JSON Boolean true for the existing transfer confirmation; the MCP client is responsible for obtaining the person's real confirmation before calling. The server still enforces the application prerequisites and review policies.

## 4. Local usage

Start the existing application with its configured native database and environment. For local use bind it to loopback:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Authenticate through the existing `POST /api/v2/auth/login` endpoint with your provisioned user and obtain its expiring bearer session token. The MCP endpoint is `http://127.0.0.1:8000/mcp`. Keep the token in the client's protected configuration or memory.

Any MCP host supporting Streamable HTTP and a custom Authorization header can configure this endpoint with `Authorization: Bearer <session-token>`. Use its existing secure secret mechanism; no credentials belong in the repository. Example MCP client interaction after initialization:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/call",
  "params": {"name": "list_workspaces", "arguments": {}}
}
```

Include `Accept: application/json, text/event-stream`, `Content-Type: application/json`, the negotiated `MCP-Protocol-Version` and the bearer header. Next select an accessible workspace and brand using the returned IDs, list source grants or model experiments, then call a compatible tool. For a draft, the client must obtain transfer confirmation and supply a new UUID request ID; a retry uses the same ID. Review the resulting draft in the existing CRM interface.

The application has its own bearer authentication and does not yet expose MCP OAuth discovery or dynamic client registration. Remote clients that require only standard OAuth discovery cannot connect directly until that is implemented. Production TLS, edge rate limiting, remote client authorization, independently approved operational data and public deployment remain deployment prerequisites.

## 5. Verification

The native tests use disposable PostgreSQL databases. They additionally authenticate real user sessions, exercise scoped CRM account lookup and analytics, generate a workflow with a controlled AI response, retry its request, run a source-authorized dry-run, assert zero workflow releases and deny revoked source access. Existing ICP, personalized outreach and retention scenarios exercise the corresponding MCP draft operations with controlled responses and their original request IDs. Public business dataset testing starts five real benchmark workspaces and verifies model listing, all nine original evaluated prediction replays, and registered explanation evidence through MCP. Exactly nine research prediction records and zero operational prediction records remain.

The official MCP Python SDK 1.26.0 independently negotiated the 2025-11-25 protocol through the real ASGI transport, discovered all 20 tools, decoded a typed tool result and received a controlled invalid-argument error. Its isolated identity and service fixture isolate the wire protocol test; real authentication and source behavior are covered by the native tests.

- [Server transport](../backend/mcp_routes.py)
- [Tool definitions and integration](../backend/mcp_tools.py)
- [MCP protocol tests](../tests/test_mcp_protocol.py)
- [Native CRM tests](../tests/test_crm.py)
- [Real benchmark integration tests](../tests/test_public_platform_evaluation.py)
- [Official SDK probe](../tests/verify_mcp_sdk.py)
- [SDK verification results](../analysis/results/v2/mcp-integration/sdk-verification.json)

The full regression suite passed 120 cases with zero failures and zero skips. Following the final MCP transport and source checks, ten targeted protocol/native cases passed again. The final all-nine-experiment benchmark test also passed. The official SDK probe passed twice. [Aggregate verification](../analysis/results/v2/mcp-integration/verification.json). Run the full regression tests with the configured native disposable PostgreSQL environment. The official MCP SDK probe is optional and requires the separate `mcp==1.26.0` test dependency. Run `python tests/verify_mcp_sdk.py` from the repository root with the project on PYTHONPATH. No actual provider credits, permissions or production client records were used in the MCP verification.

Protocol references: [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports), [MCP lifecycle](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), [MCP tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools).
