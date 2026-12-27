# Phase 6, Step 3 — Permissions, integrations and workflow safeguards

This milestone verifies the security and workflow boundaries of the current application using native disposable PostgreSQL databases, actual FastAPI routes, controlled provider fault responses, live read-only credential checks and browser smoke tests. It also corrects the specific failure modes uncovered during verification.

## 1. Permissions and tenant isolation

The native authorization suite covers all nine workspace roles (owner, admin, marketing, sales, partnerships, RevOps, analyst, viewer, service), including read/write/review rules, company isolation, brand selection, expired and revoked sessions, disabled accounts, generic login failure and lockout, and immediate membership revocation. Spoofed actor/workspace headers cannot grant another company's access. SQL row-level security and runtime credential restrictions are exercised independently of the HTTP layer.

Database and model tests verify audited source restrictions, exact feature and model contracts, artifact hash failure, incompatible workspace/source grants, private model serving, research prediction history and revoked source denial. The public dataset evaluation also verifies that all six historical sources remain barred from operational use. The project still requires independently approved operational data to exercise the platform with actual customer identities.

## 2. Integration safeguards

The Apollo and Clay services use backend-only credentials, explicit provider scope, active source grants, bounded requests and reviewed candidate/evidence records. Native test scenarios check role denial, discovery replay, candidate review, account linkage, Clay submission, polling and evidence deduplication.

Fault injection tested HTTP redirect/authentication/authorization/rate-limit/server errors (301, 401, 403, 429, 500, 503), transport timeout, malformed JSON, non-object response envelopes, malformed nested Apollo and Clay fields, incomplete AI completions and invalid AI JSON. The resulting errors are contained and redacted. A native provider failure returns HTTP 502 and creates no provider event. Polling an unrelated run reference is denied before invoking the provider. Revocation prevents repeating a provider call or reapproving a previously linked prospect.

The verification uncovered three response and lineage gaps. The provider adapter now rejects incorrectly typed organization/enrichment payloads before processing. The AI adapter rejects malformed response envelopes and converts invalid nested structures into controlled AI errors. Apollo candidate linkage and Clay enrichment now recheck the account's own current source authorization, including previously linked records, preventing a valid provider grant from authorizing a revoked account.

### Live credential checks

| Provider | Endpoint | Result |
|---|---|---|
| Apollo | GET /api/v1/auth/health | HTTP 200; authenticated |
| Clay | GET /public/v0/me | HTTP 200; authenticated |
| Groq | GET /openai/v1/models | HTTP 200; configured model available |

The live checks used the existing local environment keys and retained only aggregate status. They did not initiate prospect search, enrichment, generation or send customer data. Provider requests in the native regression use controlled responses. Earlier bounded live discovery/enrichment and AI generation results remain documented in Phase 3 and Phase 4; live credential availability does not establish a successful customer integration.

Official endpoint documentation: [Apollo key health](https://docs.apollo.io/docs/test-api-key), [Clay authenticated REST call](https://agent-docs.clay.com/blog/code-example/which-software-can-create-an-api-key-and-make-a-first-rest-call-with-the-clay-cli), [Groq supported models](https://console.groq.com/docs/models).

## 3. Workflow safeguards

The authenticated Workflow Studio enforces supported graph nodes, legal triggers, typed condition values, acyclic valid paths, scoped stage references and human-reviewed release versions. Channel permission gates are checked using current evidence. External delivery and operational prediction execution are deliberately unavailable in dry-run workflows.

The native tests execute permission-denied and permission-eligible branches, validate side-effect-free step traces and verify that no tasks, outreach drafts or dispatches are created by preview. Approval requires a successful preview. The implemented revision additionally requires a successful preview whose captured context still matches current trigger/account/permission evidence and whose steps recorded no side effects. Changes to permission or a revoked trigger/source invalidate the prior release evidence. Replays and history cannot expose a revoked trigger context. A fresh request ID can be used to preview a current version again when authorized evidence is available.

The existing outreach, ICP/ABM, retention and campaign tests include role limits, explicit user review, permission expiration/revocation, immutable evidence, stale recommendations, AI failures and replay checks. No external delivery occurred during verification.

## 4. Browser and automated results

The browser runs actual application assets and isolates the APIs with controlled responses. Six scenarios validate Workflow Studio, revenue dashboards, customer intelligence, campaign optimization, compatibility monitoring and the public-data Model Lab. They cover rendering, interactive filters, graph edits, approval states and unavailable-state handling with no reported browser errors.

![Automated safeguard verification](../analysis/results/v2/safeguard-verification/safeguard-verification.png)

| Automated category | Passed | Failed | Skipped |
|---|---:|---:|---:|
| Authentication and permissions | 24 | 0 | 0 |
| Provider and AI integration | 9 | 0 | 0 |
| Workflow and human approval | 23 | 0 | 0 |
| Data and model safeguards | 48 | 0 | 0 |
| Business feature regression | 11 | 0 | 0 |
| Total | 115 | 0 | 0 |

All 115 full regression cases passed. Following the final history access correction, all six targeted transport and native provider/workflow checks passed again. Six browser scenarios and three live credential checks passed.

The plotted categories assign each automated test case to a single primary subject. The results count test cases, not the number of individual assertions or a percentage of all possible vulnerabilities.

## 5. Reproduction and limitations

Run `python -m analysis.v2.safeguard_verification` with the native disposable test environment configured. It records counts by test category, aggregate results and the visualization. The targeted fault cases can be run with `python -m unittest discover -s tests -p test_safeguard_faults.py -v`. The browser scripts in the tests directory require a running local application and Playwright/Chrome.

- [Regression evidence](../analysis/results/v2/safeguard-verification/regression-verification.json)
- [Live provider health](../analysis/results/v2/safeguard-verification/live-provider-health.json)
- [Browser verification](../analysis/results/v2/safeguard-verification/browser-verification.json)
- [Fault-injection tests](../tests/test_safeguard_faults.py) and [native CRM tests](../tests/test_crm.py)

These tests demonstrate the reviewed application boundaries. They do not establish exhaustive security, regulatory certification, production load tolerance, real company permission/consent coverage, provider availability guarantees or commercial performance. Tenant-specific secret isolation, durable provider orchestration after ambiguous remote timeouts, deployment security configuration and operational data/model approval remain pilot/deployment prerequisites.
