"""Isolated protocol/identity fixtures only; no business dataset or external action."""
import unittest
from types import SimpleNamespace
from uuid import UUID
from backend import handoff_policy as p


def key(n):
    return UUID(int=n)


class ReviewedHandoffPolicyTests(unittest.TestCase):
    def setUp(self):
        self.opportunity = {"id": key(1), "contact_id": key(2), "account_id": key(3), "outcome": "open"}
        self.contact = {"id": key(2), "account_id": key(3), "archived_at": None}
        self.account = {"id": key(3), "archived_at": None}
        self.draft = {"id": key(4), "draft_group": key(5), "revision": 2, "contact_id": key(2), "channel": "email"}
        self.latest = dict(self.draft)
        self.review = {"id": key(6), "draft_id": key(4), "contact_id": key(2), "channel": "email", "decision": "approved"}
        self.permission = {"eligible": True, "current_event_id": key(7)}
        self.request = SimpleNamespace(request_id=key(8), assigned_to=key(9), team="sales", sla_minutes=60, approved_draft_id=key(4))

    def proof(self):
        return p.evidence(self.opportunity,self.draft,self.latest,self.review,self.permission,self.contact,self.account)

    def linked(self):
        facts = p.request_facts(self.proof(), self.request)
        event = {"event_type": "handoff_requested", "external_key": str(key(8)), "opportunity_id": key(1),
                 "account_id": key(3), "contact_id": key(2), "facts": facts}
        handoff = {"id": key(8), "opportunity_id": key(1), "assigned_to": key(9), "team": "sales"}
        return handoff,event

    def test_exact_link_and_proof(self):
        proof=self.proof()
        self.assertEqual(proof["approved_draft_id"],str(key(4)))
        self.assertEqual(proof["permission_event_id"],str(key(7)))
        handoff,event=self.linked()
        p.check_retry(handoff,event,key(1),self.request)
        p.check_acceptance(handoff,event,self.opportunity,proof)

    def test_closed_or_missing_contact(self):
        self.opportunity["outcome"]="won"
        with self.assertRaises(p.HandoffPolicyError): self.proof()
        self.opportunity["outcome"]="open"; self.opportunity["contact_id"]=None
        with self.assertRaises(p.HandoffPolicyError): self.proof()

    def test_cross_contact_or_account(self):
        self.draft["contact_id"]=key(99)
        with self.assertRaises(p.HandoffPolicyError): self.proof()
        self.draft["contact_id"]=key(2); self.contact["account_id"]=key(99)
        with self.assertRaises(p.HandoffPolicyError): self.proof()

    def test_archived(self):
        self.account["archived_at"]="archived"
        with self.assertRaises(p.HandoffPolicyError): self.proof()

    def test_superseded_revision(self):
        self.latest["id"]=key(99)
        with self.assertRaisesRegex(p.HandoffPolicyError,"latest"): self.proof()

    def test_unreviewed_rejected_and_nonmatching_review(self):
        exact=self.review
        for review in (None,{**exact,"decision":"rejected"},{**exact,"draft_id":key(99)},{**exact,"channel":"call"}):
            self.review=review
            with self.subTest(review=review),self.assertRaises(p.HandoffPolicyError): self.proof()

    def test_no_current_permission(self):
        self.permission["eligible"]=False
        with self.assertRaises(p.HandoffPolicyError): self.proof()

    def test_reissued_eligible_permission_requires_new_reviewed_request(self):
        handoff,event=self.linked()
        self.permission["current_event_id"]=key(100)
        with self.assertRaisesRegex(p.HandoffPolicyError,"evidence changed"):
            p.check_acceptance(handoff,event,self.opportunity,self.proof())

    def test_tampered_link(self):
        handoff,event=self.linked()
        event["contact_id"]=key(99)
        with self.assertRaises(p.HandoffPolicyError):
            p.check_acceptance(handoff,event,self.opportunity,self.proof())

    def test_reused_request_id_with_changed_payload(self):
        handoff,event=self.linked()
        self.request.sla_minutes=120
        with self.assertRaises(p.HandoffPolicyError):
            p.check_retry(handoff,event,key(1),self.request)

    def test_malformed_identifier_rejected(self):
        self.review["id"]="not-an-id"
        with self.assertRaises(p.HandoffPolicyError): self.proof()


if __name__=="__main__":
    unittest.main()
