"""Deterministic retention prioritization and structured recommendation contracts."""
import unittest
from unittest.mock import patch
from backend import ai_icp,ai_retention,retention

class RetentionTests(unittest.TestCase):
    def test_observed_state_and_missing_evidence(self):
        self.assertEqual(retention.signals("cancelled",80,None)["priority"],"high")
        self.assertEqual(retention.signals("paused",80,1)["priority"],"high")
        self.assertEqual(retention.signals("expired",80,1)["priority"],"high")
        self.assertEqual(retention.signals("active",90,None)["priority"],"unknown")
        self.assertEqual(retention.signals("active",90,30)["priority"],"medium")
        self.assertEqual(retention.signals("active",90,29)["priority"],"low")
        self.assertEqual(retention.signals("trial",14,2)["priority"],"medium")
    def test_recommendation_is_bounded_and_action_allowlisted(self):
        context=retention.signals("paused",80,30)
        data={"action":"investigate_pause","rationale":"Recorded pause.","next_steps":"Review needs with account owner.","due_days":3}
        self.assertEqual(ai_retention.validate(data,context),data)
        for invalid in ({**data,"action":"send_discount"},{**data,"due_days":31},{**data,"due_days":"3"}):
            with self.assertRaises(ai_icp.AIError): ai_retention.validate(invalid,context)
    def test_model_only_gets_context(self):
        context=retention.signals("paused",80,30)
        data={"action":"investigate_pause","rationale":"Recorded pause.","next_steps":"Review needs.","due_days":3}
        with patch.object(ai_icp,"structured",return_value=data) as provider:
            self.assertEqual(ai_retention.generate(context),data)
            self.assertEqual(provider.call_args.args[1],context)
            self.assertEqual(provider.call_args.args[3],"retention_recommendation")
