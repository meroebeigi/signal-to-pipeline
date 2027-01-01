"""Explicit, transactional human-reviewed outreach-to-sales handoff.

The immutable CRM trigger event stores the exact approval/permission/identity
references. This is separate from the existing non-outreach manual handoff.
"""
from uuid import UUID
from backend import crm, outreach, handoff_policy as policy


def _check(fn, *args):
    try:
        return fn(*args)
    except policy.HandoffPolicyError as exc:
        raise crm.Conflict(str(exc)) from None


def approval_evidence(conn, workspace, brand, opportunity, draft_id):
    crm.source_for(conn, workspace, brand, opportunity["source_authorization_id"])
    draft = crm.one(conn, "outreach_drafts", workspace, brand, draft_id)
    if opportunity["contact_id"] is None or opportunity["contact_id"] != draft["contact_id"]:
        raise crm.Conflict("Draft contact must match the selected opportunity contact")
    contact, account, _ = outreach.contact_context(conn, workspace, brand, draft["contact_id"])
    # Match the existing outreach review lock order: permission, then draft group.
    permission = outreach.require_permission(conn, workspace, brand, draft["contact_id"], draft["channel"])
    outreach.lock(conn, workspace, brand, draft["draft_group"])
    latest = outreach.latest(conn, workspace, brand, draft["draft_group"])
    review = conn.execute("""SELECT * FROM stp.outreach_reviews
        WHERE workspace_id=%s AND brand_id=%s AND draft_id=%s""",
        (workspace, brand, draft_id)).fetchone()
    return _check(policy.evidence, opportunity, draft, latest, review, permission, contact, account)


def request(dsn, token, workspace, brand, opportunity_id, payload):
    if not payload.confirm_link:
        raise crm.Conflict("Explicit confirmation of the reviewed opportunity link is required")
    with crm.scope(dsn, token, workspace, brand, True) as (conn, actor, _):
        # Serialize retries even if the same request ID is submitted with another opportunity.
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                     (f"reviewed-handoff:{workspace}:{brand}:{payload.request_id}",))
        opportunity = crm.one(conn, "opportunities", workspace, brand, opportunity_id, True)
        source = crm.source_for(conn, workspace, brand, opportunity["source_authorization_id"])
        try:
            existing = crm.one(conn, "handoffs", workspace, brand, payload.request_id)
        except crm.Missing:
            existing = None
        if existing:
            event = crm.one(conn, "activity_events", workspace, brand, existing["trigger_event_id"])
            _check(policy.check_retry, existing, event, opportunity_id, payload)
            return existing  # No new business mutation on an exact retry.
        proof = approval_evidence(conn, workspace, brand, opportunity, payload.approved_draft_id)
        # Opportunity row and draft-group advisory lock serialize competing requests,
        # including a different opportunity trying to reuse the same draft revision.
        duplicate = conn.execute("""SELECT h.id FROM stp.handoffs h
            JOIN stp.activity_events e ON (e.workspace_id,e.brand_id,e.id)=
                (h.workspace_id,h.brand_id,h.trigger_event_id)
            WHERE h.workspace_id=%s AND h.brand_id=%s
              AND e.facts->>'handoff_kind'=%s AND e.facts->>'approved_draft_id'=%s LIMIT 1""",
            (workspace, brand, policy.KIND, proof["approved_draft_id"])).fetchone()
        if duplicate:
            raise crm.Conflict("This approved draft revision already has a reviewed handoff")
        facts = policy.request_facts(proof, payload)
        return crm.create_handoff_in_scope(conn, workspace, brand, actor, opportunity,
                                           source, payload, facts)


def revalidate_for_acceptance(conn, workspace, brand, handoff, opportunity):
    event = crm.one(conn, "activity_events", workspace, brand, handoff["trigger_event_id"])
    facts = event.get("facts") or {}
    if "handoff_kind" not in facts:
        return  # Preserve separately initiated, non-outreach handoffs.
    if facts.get("handoff_kind") != policy.KIND:
        raise crm.Conflict("Unknown reviewed handoff evidence version")
    try:
        draft_id = UUID(policy.as_id(facts.get("approved_draft_id")))
    except policy.HandoffPolicyError as exc:
        raise crm.Conflict(str(exc)) from None
    current = approval_evidence(conn, workspace, brand, opportunity, draft_id)
    _check(policy.check_acceptance, handoff, event, opportunity, current)
