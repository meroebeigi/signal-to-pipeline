# Phase 3, Step 5 — Apollo discovery and Clay enrichment

## Implementation and status

The CRM now has a Prospect discovery screen with company search, candidate review, account linking and Clay company enrichment evidence. Both API keys authenticated successfully. A bounded Apollo search returned one company. Clay initially returned `404 Routine not found` for the older documented routine. The connected Clay catalog supplied the current routine ID, which completed live enrichment with seven populated company fields. Real operational CRM data authorization remains pending. The isolated database tests exercise both workflows with controlled provider responses.

## 1. Configure credentials

Keep API keys in the operating environment on the backend. The existing private `class4/.env` file can be used. The required variable names are `APOLLO_API_KEY` and `CLAY_API_KEY`; optional `CLAY_COMPANY_ROUTINE_ID` selects an explicitly available company enrichment routine with the documented input/output contract. Neither keys nor raw provider responses belong in Git, frontend JavaScript or API responses.

When launching the API, load the two provider variables from the private environment file in the same process environment as the existing database variables. For Windows PowerShell, substitute the actual local file path for `<private-env-file>`:

```powershell
foreach ($line in Get-Content -LiteralPath '<private-env-file>') {
    if ($line -match '^\s*(APOLLO_API_KEY|CLAY_API_KEY|CLAY_COMPANY_ROUTINE_ID)\s*=\s*(.+?)\s*$') {
        [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim('"').Trim("'"), 'Process')
    }
}
```

The local backend uses one credential per provider. Before multi-customer deployment, use tenant-specific secrets and an isolated credential resolver. Configure an operational source through the existing independent data eligibility review, authorize its purpose and brand, and provision a workspace administrator. The trusted operator can then register a connection (run once per approved provider source):

```text
python -m backend.register_provider --workspace WORKSPACE_UUID --brand BRAND_UUID --authorization SOURCE_AUTHORIZATION_UUID --provider apollo --account APPROVED_PROVIDER_ACCOUNT_REF --admin ADMIN_EMAIL
```

Use `--provider clay` for the independently authorized Clay source. This step requires an actual approved operational source. The historical benchmark sources cannot be used to approve these CRM imports. The operator command stores a credential variable reference, not its value.

## 2. Apollo discovery and review

The CRM calls its authenticated brand-scoped integration route. The backend checks membership, write privileges, the active provider connection, operation scope and data source eligibility. The company name and optional geography are submitted to Apollo's company search endpoint, bounded to 1–10 companies. The response is reduced to company ID, name, domain, industry and employee count. An append-only provider event records the scoped request and payload fingerprint; prospect candidates are created with discovery status.

A reviewer can reject a candidate or link it to an existing account by normalized domain. If no account exists, the reviewed fields pass through the existing account command contract and create a source-authorized CRM account. An audit event records the action. Duplicate clicks with the same request ID reuse committed discovery results.

## 3. Clay company enrichment

Select an existing account with a valid company domain and an approved Clay connection. The backend starts a one-company routine with a durable request ID and records the returned run identifier. The next step polls the run; an in-progress response keeps the job pending. On completion, its allowlisted firmographic fields are stored as candidate enrichment evidence with the linked CRM account, provider event, observation time and run reference. A mismatched domain is rejected. No enrichment automatically overwrites CRM fields, creates a contact or triggers outreach. The same submitted request and run reference can be polled repeatedly without duplicating evidence.

The UI provides a status check while the page session remains open; the API supports resuming with the original request and run identifiers. Provider submission is synchronous until the initial HTTP response and uses bounded timeouts. Known committed requests are replay-safe. If a timeout or crash happens before the provider event commits, the external outcome may be ambiguous; verify the provider activity before retrying. Production durable job orchestration and tenant-specific credentials remain deployment work.

## 4. Testing and live observations

- Both provider credential health endpoints returned HTTP 200.
- One live Apollo company search returned one company. No individual contact or provider response was retained.
- Clay initially returned HTTP 404 for the older documented routine. A missing-input validation request confirmed `Routine not found`. The connected Clay catalog identified the current `Enrich Company` routine (`function:t_0tnwlsiWa5yCDRDZUoy`). A subsequent bounded live request completed and returned seven populated firmographic fields. The adapter now defaults to this verified routine and supports an environment override.
- The isolated native PostgreSQL CRM test covers provider registration, authenticated discovery, viewer denial, idempotent repeats, candidate review and account linkage, Clay submission, polling and evidence deduplication using mock provider results.
- Provider unit tests cover mapping, asynchronous results, missing credentials, invalid identifiers and domain mismatch. Frontend JavaScript passes syntax validation. The full native regression suite passed 70 tests with zero skips. See the [aggregate verification record](../analysis/results/v2/provider-integrations/verification.json).

The operational database has no independently approved company source or provisioned company workspace, so live provider smoke tests run outside CRM and no provider results are inserted into the main database. These checks do not establish commercial or predictive impact.

## 5. References

- [Apollo company search API](https://docs.apollo.io/reference/organization-search)
- [Apollo authentication and API keys](https://knowledge.apollo.io/hc/en-us/articles/4416173158541-Automate-Your-GTM-with-Apollo-API)
- [Clay public API key setup](https://university.clay.com/docs/guide-find-clay-api-key)
- [Clay company enrichment example and protocol](https://agent-docs.clay.com/blog/code-example/which-software-can-enrich-signups-from-an-email-address-with-python)
- [Clay asynchronous workflow protocol](https://agent-docs.clay.com/how-to-trigger-a-gtm-workflow-from-your-own-backend-and-poll-for-results-via-api)

**Implementation:** [Provider adapters](../backend/providers.py), [integration services](../backend/integrations.py), [HTTP routes](../backend/integration_routes.py), [CRM UI](../frontend/crm/), [operator registration](../backend/register_provider.py), [provider tests](../tests/test_providers.py), [native CRM tests](../tests/test_crm.py).
