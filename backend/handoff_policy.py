"""Pure reviewed-outreach handoff policy; never sends or approves a message."""
from uuid import UUID

KIND = "reviewed_outreach_v1"


class HandoffPolicyError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise HandoffPolicyError(reason)


def as_id(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise HandoffPolicyError("Linked handoff evidence has an invalid identifier") from None


def evidence(opportunity, draft, latest, review, permission, contact, account):
    """Build the exact immutable evidence snapshot after transactional source checks."""
    require(opportunity["outcome"] == "open", "Opportunity closed")
    require(opportunity.get("contact_id") is not None, "Opportunity requires an explicit linked contact")
    require(draft["contact_id"] == contact["id"] == opportunity["contact_id"]
            and contact["account_id"] == account["id"] == opportunity["account_id"],
            "Draft contact and account must match the selected opportunity")
    require(not contact["archived_at"] and not account["archived_at"], "Contact or account archived")
    require(latest is not None and latest["id"] == draft["id"], "Only the latest draft revision can be handed off")
    require(review is not None and review["decision"] == "approved"
            and review["draft_id"] == draft["id"] and review["contact_id"] == contact["id"]
            and review["channel"] == draft["channel"], "The exact draft requires human approval")
    require(permission.get("eligible") is True and permission.get("current_event_id") is not None,
            "Current eligible channel permission required")
    return {"handoff_kind": KIND, "approved_draft_id": as_id(draft["id"]),
            "draft_group": as_id(draft["draft_group"]), "revision": draft["revision"],
            "review_id": as_id(review["id"]), "permission_event_id": as_id(permission["current_event_id"]),
            "opportunity_id": as_id(opportunity["id"]), "contact_id": as_id(contact["id"]),
            "account_id": as_id(account["id"]), "channel": draft["channel"]}


def request_facts(proof, request):
    return {**proof, "request_id": as_id(request.request_id), "team": request.team,
            "assigned_to": as_id(request.assigned_to), "sla_minutes": request.sla_minutes}


def check_retry(handoff, event, opportunity_id, request):
    """Exact retry is read-only, even if the existing handoff has been decided."""
    facts = event.get("facts") or {}
    require(facts.get("handoff_kind") == KIND and handoff["opportunity_id"] == opportunity_id
            and event["opportunity_id"] == opportunity_id and event["event_type"] == "handoff_requested"
            and event["external_key"] == as_id(request.request_id)
            and facts.get("approved_draft_id") == as_id(request.approved_draft_id)
            and facts.get("request_id") == as_id(request.request_id)
            and facts.get("team") == request.team and handoff["team"] == request.team
            and facts.get("assigned_to") == as_id(request.assigned_to)
            and handoff["assigned_to"] == request.assigned_to
            and facts.get("sla_minutes") == request.sla_minutes,
            "Request ID already in use for a different handoff")


def check_acceptance(handoff, event, opportunity, current):
    """Reject changed approval, opportunity, contact, channel or permission evidence."""
    stored = event.get("facts") or {}
    require(event["event_type"] == "handoff_requested" and event["opportunity_id"] == opportunity["id"]
            and event["account_id"] == opportunity["account_id"] and event["contact_id"] == opportunity["contact_id"]
            and handoff["opportunity_id"] == opportunity["id"]
            and event["external_key"] == as_id(handoff["id"])
            and stored.get("request_id") == as_id(handoff["id"])
            and stored.get("assigned_to") == as_id(handoff["assigned_to"])
            and stored.get("team") == handoff["team"],
            "Stored reviewed handoff does not match the opportunity")
    require(all(stored.get(k) == v for k, v in current.items()),
            "Reviewed handoff evidence changed; cancel or reject and create a fresh reviewed request")
