# Phase 4, Step 2 — Personalized outreach and human approval queue

## 1. Workflow and boundaries

The authenticated CRM now includes an Outreach & approval screen for email, LinkedIn, WhatsApp and calling scripts. It uses authorized CRM contacts and accounts, optional approved ABM profile context, existing permission evidence, versioned outreach drafts and human review. The feature prepares and approves copy for manually handled outreach. Campaign analytics rely on authorized recorded activity. No external message was sent or dispatch created in Step 2.

```mermaid
flowchart LR
    A[Authorized CRM contact and account] --> B[Current channel permission]
    C[Optional approved ABM target] --> D[Minimized AI context]
    B --> D
    D --> E[Groq structured draft]
    E --> F[Local identity substitution]
    F --> G[Revision and approval queue]
    G --> H[Human review]
    H --> I[Approved latest revision or rejection]
```

## 2. Record and check channel permission

A human brand reviewer records the contact, channel, factual state (`eligible`, `unknown`, `suppressed` or `revoked`), independently authorized source, evidence reference and optional expiry. The server records the observation time, appends the immutable `permission_events` record, and updates the composite `channel_permissions` pointer in one transaction. Repeating the same event request is inert; an older observation cannot rewind the pointer. The evidence reference should identify the real permission record held by the organization. The system does not mechanically infer permission from a contact email, Apollo discovery or Clay enrichment.

Draft generation, editing and approval require active permission on that exact contact and channel, with applicable source authorization and unexpired evidence. Missing, unknown, suppressed, revoked or expired permission blocks these actions. Rejection can still be recorded on the latest revision, even if the contact's permission has changed. The queue displays the current eligibility independently from the historical review outcome. These are engineering controls for permission-aware outreach; an organization still needs to establish the lawful basis, channel rules and authorized source purpose for actual recipients. The application cannot determine legal permission solely from a user's recorded label.

## 3. Generate an individualized draft

Select a contact and one eligible channel, then configure the tone (professional, friendly, concise or consultative), language (English, Danish, German, Swedish or French) and objective (introduction, meeting, follow-up or reactivation). If an ICP profile is selected, the account must have an approved ABM target under that profile. The user explicitly confirms external AI transfer of minimized business context. The backend checks the contact and account sources and sends only bounded industry, country, employee-size band, job role, selected settings and optional descriptive profile fit context. Names, emails, domains, contact/account IDs and personal contact details remain local; the role and firmographics can still be identifying in context, so authorization for the provider transfer is required.

The existing Groq `openai/gpt-oss-20b` structured-output adapter is reused; OpenAI remains explicitly configurable. The schema requires a subject and message. Email requires a subject; LinkedIn, WhatsApp and call scripts use an empty subject. The prompt prohibits invented facts, contact details, links and fictitious relationship history, and directs the model to use three defined placeholders. The backend validates the response, checks channel limits and resolves contact/company identity placeholders locally. The actual sender name must be supplied by a user before approval where a sender placeholder exists. The AI output is a suggestion, subject to human review.

Every request has a request UUID, validated AI generation request, provider/model, input evidence digest, terminal output fingerprint and append-only outreach draft. Completed output is stored as a private canonical inline artifact with the grounding snapshot and rendered body in `ai_runs`; the draft references its completed run. AI failures produce a failed run and no fabricated draft. Replaying a committed request returns the same result. The current synchronous provider call is bounded; a crash before transaction commit may leave ambiguous external usage and should be checked before retrying.

## 4. Versioned approval queue

The queue shows each draft, channel, author, revision, review decision and current permission. Users can edit the copy into a new immutable human-authored version or regenerate the latest version with AI. Both operations append a revision under the same draft group/contact/channel; earlier revisions are marked superseded in the queue, preserving their historical approval or rejection. Email edits require a valid subject and message, and final copy is checked against channel length constraints. Unresolved personalization placeholders block approval.

A reviewer must have the brand's explicit review capability. Approval checks that the current exact channel is eligible, contact/account sources are still authorized, and the draft is the latest revision. Rejection records the reviewer's reason. The database enforces one review per immutable draft; a changed decision requires a new revision. Record permission, create draft and human review actions are audited. An approved historical revision is not a transferable approval for a later version. Manual outreach must use the latest approved revision and recheck current channel permission.

The CRM uses the established workspace/brand selectors, purple interface and authenticated API. No personal data is added to the main database during tests. No provider dispatch, contact import, automated outreach or actual recipient action is triggered by this module.

## 5. Verification

The live Groq adapter returned schema-valid outputs for four bounded structural-context checks. No real contact identities were transmitted or stored, and no message was sent.

| Channel | Subject | AI message characters |
|---|---|---:|
| Email | Present | 403 |
| LinkedIn | Absent | 299 |
| WhatsApp | Absent | 369 |
| Call | Absent | 146 |

Unit tests exercise channel output contracts, local placeholder rendering, link/token rejection, human email format, context minimization and field filtering. Native PostgreSQL integration tests use a disposable structural database and test missing permission, viewer denial, explicit transfer confirmation, permission replay, AI run replay, personalized local rendering, unresolved-placeholder blocking, immutable manual edits, approval, regeneration, rejection, superseded status, revoked and expired permission, failed generation and zero created dispatches. The complete native regression suite passed 80 tests with zero failures and zero skips. Final targeted outreach and CRM checks passed 10 tests. HTTP readiness and CRM HTML/JavaScript/CSS returned 200; unauthenticated outreach queue access returned 401. See the [aggregate verification record](../analysis/results/v2/outreach-approval/verification.json). The actual operational database remains unpopulated until independently authorized company workspace/contact/permission evidence is available. These technical tests do not establish reply rates, conversion rates or compliance of real campaigns.

**Implementation:** [AI drafting adapter](../backend/ai_outreach.py), [outreach service](../backend/outreach.py), [API routes](../backend/outreach_routes.py), [CRM UI](../frontend/crm/), [outreach unit tests](../tests/test_outreach.py), [native CRM tests](../tests/test_crm.py).

**Provider configuration:** [Groq structured outputs](https://console.groq.com/docs/structured-outputs), [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
