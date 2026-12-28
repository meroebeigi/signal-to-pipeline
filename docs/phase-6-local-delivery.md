# Phase 6, Step 4 — Local application delivery and final portfolio

## Scope

The final delivery runs locally. The public deployment milestone was revised at the project owner's request. The application and MCP server use loopback addresses, and public hosting is deferred. The project is complete for the agreed local technical and research scope. Operational model validation and real company outcomes remain future evidence.

## 1. Local runtime

The existing PostgreSQL 16.16 cluster is bound to 127.0.0.1:55432. The FastAPI/Uvicorn process is bound to 127.0.0.1:8000. The running database has eight reviewed migrations and uses restricted runtime credentials. The local launcher loads the restricted DSN and optional provider environment variables, starts the existing native cluster if stopped, checks any existing listener before restarting it, and removes migration-owner credentials from the application process environment.

| Local interface | Address |
|---|---|
| Connected workspace entry | http://127.0.0.1:8000/prototype/ |
| CRM and revenue intelligence | http://127.0.0.1:8000/crm/ |
| Private research Model Lab | http://127.0.0.1:8000/model-lab/ |
| MCP Streamable HTTP | http://127.0.0.1:8000/mcp |
| FastAPI interactive documentation | http://127.0.0.1:8000/docs |
| Health/readiness | http://127.0.0.1:8000/health/ready |

The project's local credentials are in ignored `data/processed/local-portfolio/credentials.json`. This file contains a generated local portfolio login and is created using exclusive file creation. It is not versioned. The provisioning routine uses a loopback migration-owner connection and leaves prior revocations effective. It creates an empty operational CRM workspace with one brand and seven private benchmark workspaces with eight approved source grants. All research data remain distinct from operational records. The owner setup was run twice, confirming stable workspace counts.

## 2. Start and reproduce

For the existing local installation, use PowerShell 7.4 or newer and the Python environment that contains the project dependencies:

```powershell
./scripts/Start-Local.ps1 -PythonPath python
```

If the local service is already running but needs to load updated code, add `-Restart`. Use `-PythonPath <path-to-python-executable>` when Python is not available on PATH. The optional `-ProviderEnvFile <private-file-path>` loads approved provider credential variables without printing their values. Logs are written to the ignored local portfolio directory. A native cluster already initialized in the project directory is resumed automatically; an alternate Docker database can be started using the existing Compose configuration and a configured restricted DSN.

For a new local database, install the pinned backend requirements, start PostgreSQL with Compose or native binaries, configure the local owner and restricted DSNs, and apply reviewed migrations as documented in [Phase 3, Step 1](phase-3-postgresql-fastapi.md). Set the migration-owner DSN in the private operator shell and run:

```powershell
python -m backend.local_portfolio
```

The operator command outputs only a local credential file location and workspace counts. It does not expose a generated password. Keep migration-owner credentials out of the application process environment. A fresh clone provides schemas, code and aggregate results. Source-specific raw datasets and trained artifacts must be obtained and reproduced locally using the individual dataset audit and model reproduction guides.

Use the private login in both CRM and Model Lab. CRM selects the operational workspace and excludes research workspaces from the selector. Model Lab selects one of seven benchmark workspaces. Choose an evaluated experiment to inspect metrics, charts and source-native predictions. The KKBox card remains blocked under the existing eligibility policy.

The [MCP integration guide](phase-6-mcp-integration.md) explains how to authenticate a local client with the existing expiring application bearer token. No public remote OAuth service is configured.

## 3. Final local verification

The HTTP verifier signs in with the private portfolio login, confirms eight application/health/documentation routes, authenticates the MCP server, discovers 20 tools and checks workspace isolation. It records and replays one source-native prediction per evaluated research experiment with deterministic request IDs, checks available explanations and verifies logout. All 11 evaluated experiments execute successfully; KKBox is withheld. The operational CRM returns awaiting source with unavailable KPIs, zero accounts, zero operational source grants and zero eligible operational predictions.

The official Python MCP SDK independently connects to the actual local endpoint with the private authenticated session, negotiates protocol 2025-11-25 and invokes the workspace-listing tool. The actual browser check uses the live CRM and Model Lab login and verifies the operational workspace selector, compatibility monitor, source-specific research workspace selection, evaluation chart and logout. Six additional structural browser scenarios exercise workflow editor, revenue dashboard, intelligence, campaigns, compatibility and public-data Model Lab without sending real outreach.

| Verification artifact | Evidence |
|---|---|
| Local HTTP and research predictions | [Live HTTP results](../analysis/results/v2/local-delivery/live-http-verification.json) |
| Real MCP client connection | [Live SDK results](../analysis/results/v2/local-delivery/live-sdk-verification.json) |
| Actual browser checks | [Live browser results](../analysis/results/v2/local-delivery/live-browser-verification.json) |
| Six browser regression scenarios | [Browser regression](../analysis/results/v2/local-delivery/browser-regression.json) |
| Loopback binding | [Verified addresses](../analysis/results/v2/local-delivery/loopback-bindings.json) |

![Actual local CRM](../analysis/results/v2/local-delivery/local-crm.png)

![Actual local compatibility monitor](../analysis/results/v2/local-delivery/local-compatibility.png)

![Actual local research Model Lab](../analysis/results/v2/local-delivery/local-model-lab.png)

The final full regression suite passed 120 cases with zero failures and zero skips. The renewed local audit verified all 26 audited files, ten enabled contracts and 63 evidence references with no failures. The loopback launcher and separate database-host validation passed, and the local portfolio setup remained idempotent on a repeat run. See the [final verification summary](../analysis/results/v2/local-delivery/verification-summary.json) and [refreshed source registry verification](../analysis/results/v2/compatibility/registry-verification.json). The automated test suite runs against native PostgreSQL, with disposable databases for structural integration probes. Run it from the repository root with the appropriate private test DSNs.

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/verify_local_delivery.py
node scripts/verify_local_ui.cjs
```

The optional official SDK probe requires the pinned separate test dependency `mcp==1.26.0` and the project root on PYTHONPATH. Run `python scripts/verify_local_mcp_sdk.py` with that dependency available.

## 4. Final portfolio and limitations

The [portfolio case study](PORTFOLIO_CASE_STUDY.md) summarizes the marketing automation challenge, implemented modules, technical architecture, research results, independent validation findings, screenshots and skills. The [final project report](PROJECT_REPORT.md) records the six phases and their measured evidence.

The local application is a working technical research and automation platform. Actual B2B company use, approved operational predictions, live consent evidence, commercial ROI and productivity outcomes remain unmeasured. The public deployment decision is deferred. Production secrets, external OAuth, public hosting configuration, monitoring and independent company-specific validation would be required before remote operational use.

## Connected UI refresh

The former fictional prototype has been replaced by the authenticated workspace entry. The renewed live browser check verified eight real-dataset experiments, the CRM awaiting-source state, compatibility, sign-in and sign-out, and produced 11 current screenshots with zero browser errors. The full 120-test regression suite was rerun and passed. See the [UI guide](ui-ux-prototype.md) and [browser test evidence](../analysis/results/v2/local-delivery/live-browser-verification.json).
