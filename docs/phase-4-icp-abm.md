# Phase 4, Step 1 — AI-powered ICP and ABM assistant

## 1. Purpose and workflow

The new AI ICP & ABM screen in the authenticated CRM helps marketing and sales define a target profile from observed past success, then prioritize eligible prospective accounts. The implementation uses the existing operational PostgreSQL tables, data eligibility guard, source authorizations and workspace/brand permissions.

```mermaid
flowchart LR
    A[Approved CRM accounts and won opportunities] --> B[Aggregate firmographics]
    B --> C[Structured AI ICP suggestion]
    C --> D[Human approval and immutable ICP version]
    D --> E[Explainable account fit ranking]
    E --> F[ABM review and decision]
    G[Apollo discovered accounts after review] --> E
    H[Clay candidate evidence] --> I[Review before canonical CRM updates]
    I --> E
```

## 2. Evidence preparation

The service selects non-archived accounts in the chosen operational brand and source authorization that have at least one recorded winning opportunity with the same authorization. Each account is counted once. Industry, two-letter country code and employee-size bands (`0–49`, `50–199`, `200–999`, `1000+`) are aggregated independently. At least three won accounts and one category with at least three observations are required. Categories with fewer than three observations are withheld. Names, domains, contact details, account identifiers, deal values and raw rows are excluded from the AI request. Industry labels are subject to length and format checks. This is a practical minimum-data reduction measure, not a formal anonymity guarantee. Source authorization must cover this processing and external provider transfer; the user explicitly confirms the aggregate transfer in the CRM.

The approved operational cohort is distinct from historical benchmark research. Olist, UCI, KKBox and other research datasets are not imported as a company's customer history. The data guard blocks pending and revoked sources. No fabricated operational records are inserted.

## 3. AI generation and provenance

The backend supports two explicit configurations: Groq Chat Completions with `openai/gpt-oss-20b` (local default) and OpenAI Responses with `gpt-4o-mini`. The server reads `GROQ_API_KEY` or `OPENAI_API_KEY` from its environment, with optional `STP_AI_PROVIDER` and `STP_AI_MODEL` overrides. No automatic provider fallback occurs. The local API is started with the existing private environment values; the key never reaches the browser or repository.

Both adapters request a strict JSON schema containing industry, country and size-band criteria, a rationale and suggested strategy. Pydantic and business-rule validation reject duplicate/unobserved criteria, malformed outputs and empty selections. The rationale and strategy are suggestions requiring human judgment. Only the supplied categories are allowed as factual criteria. AI runs use stable request IDs, record provider/model and aggregate input fingerprint, and retain the validated aggregate/output artifact as a scoped inline canonical JSON reference with a SHA-256 integrity fingerprint. Failed runs are persisted without a fabricated suggestion. No outreach is executed.

A live direct OpenAI request returned HTTP 401. The configured Groq key successfully returned structured output from GPT-OSS 20B on a bounded structural aggregate with three selected criteria. This confirms external API authentication and response shape on that probe; it does not demonstrate customer model accuracy. The structural probe did not enter the operational database.

## 4. Human approval and version management

The human reviewer must have the brand review capability and an active source authorization. The review endpoint verifies the completed generation output fingerprint and then records an immutable ICP version with `ai_run_id`, reviewer identity and timestamp. Users may start a profile or create a later version of an existing profile key. Reapproving the same generation returns its existing version. The original source, model and evidence are retained.

## 5. Explainable account priority

Rank eligible non-archived accounts in the brand that have no recorded won opportunity. The service revalidates each account's source authorization. For each enabled dimension, a match contributes one point. A known mismatch or missing fact contributes zero. The score is `round(100 × matched dimensions / enabled dimensions)`; data coverage is `round(100 × known dimensions / enabled dimensions)`. Results show each dimension's match, mismatch or unknown status and a recommended next action. Sort by fit, then coverage, then stable account identifier, and return the first 200. This is a configurable descriptive fit heuristic, not the historical lead scoring prediction, conversion probability or learned causal model. Missing data cannot inflate the score. Existing approved/rejected/archived target status is visible.

Apollo accounts enter this ranking only through reviewed CRM links. Clay enrichment is candidate evidence until separately reviewed into canonical account facts. The assistant does not infer a fact from an unverified enrichment. A user with review capability records an approved, rejected or archived ABM target with a rationale, scoped fit snapshot and fingerprint, reviewer and timestamp. The target record is linked to its ICP version and account. A change to the decision is audited; no campaign is launched.

## 6. Interface and verification

Open the local CRM at `/crm/` and select **AI ICP & ABM**. Choose a data authorization, confirm the aggregate transfer and generate an ICP. Review its evidence summary and strategy, approve the profile, choose a profile version and inspect ranked accounts with coverage and fit explanations. The UI presents the provider/model before generation and displays the human review state. It reuses the established purple/white CRM design.

The isolated native PostgreSQL test creates structural fixtures solely inside a disposable database, verifies generation replay, viewer denial, profile approval, version revision, failed generation persistence, rejected transfer confirmation, won-customer exclusion, prioritization and target review. Unit tests cover cohort suppression, unknown values, scoring, employee bands and unsupported AI suggestions. Local HTTP smoke checks returned 200 for readiness, CRM HTML and CRM JavaScript, and 401 for unauthenticated ABM configuration access. All 75 tests passed with zero failures and zero skips. The final regression results are recorded in the [aggregate verification file](../analysis/results/v2/icp-abm/verification.json). The actual live API check used only structural aggregate counts and did not store any operational records.

The local operational workspace still needs a genuinely approved company source and at least three recorded-won accounts with supported firmographic evidence. Results on authorized production company data and actual business impact have not been evaluated. The score is a descriptive heuristic. The local provider environment uses a single credential; multi-customer secret isolation and durable background orchestration remain deployment prerequisites. The current synchronous generation request is bounded, but a crash before transaction commit may leave ambiguous provider usage.

**Implementation:** [AI adapter](../backend/ai_icp.py), [ICP and ABM service](../backend/abm.py), [API routes](../backend/abm_routes.py), [CRM interface](../frontend/crm/), [unit tests](../tests/test_abm.py), [native CRM tests](../tests/test_crm.py).

**Provider documentation:** [Groq structured outputs](https://console.groq.com/docs/structured-outputs) and [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
