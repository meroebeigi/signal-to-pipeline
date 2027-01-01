# Pending stages — operational pilot readiness

This is the completion plan after mentor alignment. Current delivery is a local technical and research platform. The recorded portfolio had zero authorized operational accounts or predictions and zero outreach dispatches. Do not equate public benchmarks, structural tests or provider credential checks with actual participating companies or real marketing outcomes.

## Stage A — linked human-reviewed handoff

The new route `POST /api/v2/workspaces/{workspace_id}/brands/{brand_id}/crm/opportunities/{record_id}/reviewed-handoffs` is separate from the existing non-outreach/manual handoff. The request supplies a request UUID, approved draft UUID, assigned member, team, SLA and explicit confirmation. In the Outreach & approval queue, this option only appears for a current approved draft with eligible permission, an available source, a matching open opportunity/contact and an assignee. UI filters are advisory; the server checks all requirements.

In the same scoped database transaction, the service locks the opportunity, checks active operational authorization, contact/account membership, current channel eligibility, latest draft revision and its exact approval. It records draft/revision, review, current permission event, opportunity/contact/account, assignee/team/SLA and version marker in the existing append-only `handoff_requested` activity facts; the handoff has the existing scoped FK to this trigger event. No new schema migration is necessary. Draft/review/permission references are application-validated JSON evidence, **not additional relational foreign keys**. Exact retry returns the prior record; a different request cannot reuse the same reviewed draft across opportunities. For acceptance, the authorized reviewer/assignee must separately record a decision. Reviewed handoffs are rechecked with the same current source, exact review/latest revision and permission event; a new eligible permission event still invalidates the original evidence. Reject/cancel a stale handoff where permitted and begin a fresh approved revision. Existing manual handoffs do not pretend to have outreach approval. No message is sent or automatically approved by either path.

### Verification

Run the following on a configured project:

```bash
python -m unittest discover -s tests -p test_handoff_policy.py -v
python -m unittest discover -s tests -p test_core_mvp.py -v
python -m unittest discover -s tests -p test_operational_readiness.py -v
python scripts/verify_core_mvp.py
```

These use source/route evidence and software-only protocol fixtures. The new isolated native PostgreSQL test is in `tests/test_crm.py`:

```bash
python -m unittest discover -s tests -p test_crm.py -v
```

Set private authorized test DSNs as described in [local delivery](phase-6-local-delivery.md). The native test checks unapproved and cross-contact denial, scope/role restrictions, exact replay, duplicate prevention, explicit acceptance and ownership, revocation/reissued permission/supersession, cancellation and zero dispatch. This is a disposable database structural probe, not fictional commercial research. The offline checks passed in the alignment editing environment; native PostgreSQL/API and live browser rendering need the full configured repository/runtime and have not yet been rerun. Rerun the full native suite before marking Stage A runtime-verified.

## Stage B — real company pilot and source authorization

Use:

```bash
python -m scripts.check_operational_readiness
python -m scripts.check_operational_readiness --live
```

The first uses recorded local evidence and the current registry; the second reads current scoped loopback application state and source grants (no mutations after authentication except logout). Both deliberately report `pilot_not_validated`, including if data is visible. This is a readiness aid, not authorization or model approval.

Obtain the following in a private environment from an actual participating B2B business or its authorized data owner:

- Explicit source purpose, permitted use, workspace/brand, access roles, contact/channel evidence, permitted AI transfer, retention and deletion arrangements.
- Source-native company/account/contact/opportunity identifiers, relationship keys, stage and activity timestamps, outcome definitions, current stage, ownership, product facts (only if observed), currency/value units.
- A provenance manifest: original source, export time, SHA-256, schema, fields, coverage, duplicate/missing counts, authorized data location and retention. Unknown fields remain unknown. Do not enter real private company records or credentials in GitHub.
- A reviewed success measure and a historical observation window. For lead ranking, define scoring cutoff, horizon, known outcomes and label maturity; for campaign response, define action/recorded outcome and eligible channel.

The company operator must use the existing source authorization and eligibility review mechanism, not register a research benchmark as operational data or loosen default-deny policies. If no company agrees, keep the platform in educational research mode and mark the operational pilot blocked. Follow the [core pilot runbook](core-mvp.md#future-authorized-pilot--one-real-opportunity-no-external-outreach) when authorization exists.

## Stage C — operational model approval

Research models remain restricted to their audited source-native contracts. The operational registry must stay empty until approved evidence exists. For a participating company's proposed model, document:

| Gate | Required evidence |
|---|---|
| Target and source | Authorized cohort, precise observed outcome, scoring date, label horizon/maturity, appropriate missingness treatment |
| Feature contract | Known-at-decision features, schema/types, entity grain, source/time fingerprints, no leaking outcome or future state |
| Evaluation | Chronological or justified group-disjoint split, train-only preprocessing, tuning on validation, final held-out comparison with simple baseline |
| Decision quality | PR-AUC and ranking lift/capacity; calibration if probabilities are used, sample size and uncertainty; avoid claiming ranking points are probabilities |
| Approval | Model/artifact fingerprint, exact feature and source compatibility, human authorization, limitations, review/expiry and default-deny on revocation |
| Monitoring | Future drift, coverage, stability, calibration/aging, held-out outcomes and rollback/withholding criteria |

If the target cannot be measured or the source is incompatible, keep manual/reviewed rule or ICP ranking; do not activate source-specific historical weights on unrelated companies. See [blueprint review](blueprint-alignment.md).

## Stage D — company evaluation and production readiness

Validate the actual linked workflow in the agreed pilot: one permitted real opportunity → reviewed draft → explicitly linked handoff → separate acceptance → same-brand and period recorded KPIs. Capture only approved private references, timings, errors and reconciliation; no send step required. Test missing consent, edited/rejected draft, duplicate/retry, mismatched scope, permission/source revocation or expiry and role restrictions. Cross-check all displayed values against their actual source and historical window. Pilot participant feedback and measured baseline/outcomes are necessary before claiming productivity, conversion, retention or financial impact.

Production hosting, tenant-specific credentials, backups/restore, monitoring, transport/authentication/security review, approved source and data processing agreements are distinct gates; local loopback operation is not public deployment.

## Current milestone disposition

| Stage | Status |
|---|---|
| A — reviewed handoff | Implemented and offline policy/contract checks; native/live verification pending |
| B — authorized company pilot | Blocked until permitted company data/participation |
| C — operational model | Blocked until source-specific labelled cohort and approval |
| D — company results/production | Pending actual pilot evidence and production readiness |

No private source, model approval, public deployment or commercial claim was manufactured for this stage.
