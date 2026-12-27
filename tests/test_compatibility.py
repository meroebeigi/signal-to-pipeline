import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import Mock
from backend import compatibility, abm


class CompatibilityTests(unittest.TestCase):
    def test_feature_contract_dimensions_and_cutoff(self):
        guard = Mock()
        definition = {"features":["activity"],"target":"converted"}
        guard.authorize_contract.return_value = definition
        now = datetime.now(timezone.utc)
        row = dict(source_id="test",contract_id="features",mode="operational",
                   schema_sha256=compatibility.contract_digest(definition),
                   feature_values={"activity":5},observed_through=now,cutoff_at=now)
        self.assertTrue(compatibility.snapshot_valid(guard,row))
        self.assertFalse(compatibility.snapshot_valid(guard,{**row,"feature_values":{"extra":5}}))
        self.assertFalse(compatibility.snapshot_valid(guard,{**row,"observed_through":now+timedelta(days=1)}))
        with self.assertRaises(compatibility.EligibilityError):
            compatibility.snapshot_valid(guard,{**row,"schema_sha256":"0"*64})

    def test_ai_integrity(self):
        payload={"decision":"review"}
        row={"purpose":"icp","status":"completed","output_ref":'inline:icp-v1:{"decision":"review"}',
             "output_sha256":abm.fingerprint(payload)}
        self.assertTrue(compatibility.ai_valid(row))
        self.assertFalse(compatibility.ai_valid({**row,"output_sha256":"0"*64}))
        self.assertFalse(compatibility.ai_valid({**row,"status":"queued"}))
        self.assertFalse(compatibility.ai_valid({**row,"purpose":"outreach"}))
