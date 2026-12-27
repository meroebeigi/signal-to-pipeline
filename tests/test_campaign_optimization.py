"""Campaign diagnosis and bounded recommendation tests using structural evidence."""
import unittest
from datetime import date
from unittest.mock import patch
from backend import ai_campaign,ai_icp,campaign_optimization as co
from test_dashboard import fixture


def context(**overrides):
    return {"touchpoints":12,"accounts_touched":8,"first_touch_wins":2,"booked_value_minor":180000,"spend_minor":200000,"cost_partial":False,"booked_return_pct":-10,"market_spend_unavailable":False,"unattributed_wins":0,**overrides}

class CampaignOptimizationTests(unittest.TestCase):
    def test_allowed_actions_coverage_and_sample(self):
        self.assertEqual(co.actions(context(touchpoints=0,first_touch_wins=0))["priority"],"evidence_needed")
        missing=co.actions(context(spend_minor=None))
        self.assertEqual(missing["priority"],"evidence_needed")
        self.assertNotIn("review_budget_allocation",missing["allowed_actions"])
        partial=co.actions(context(cost_partial=True));self.assertIn("reconcile_spend",partial["allowed_actions"])
        unattributed=co.actions(context(unattributed_wins=1));self.assertIn("verify_attribution",unattributed["allowed_actions"])
        limited=co.actions(context(accounts_touched=4));self.assertNotIn("review_budget_allocation",limited["allowed_actions"])
        self.assertIn("review_budget_allocation",co.actions(context())["allowed_actions"])
        self.assertEqual(co.actions(context(booked_return_pct=25))["priority"],"monitor")
    def test_snapshot_uses_exact_dashboard_values_and_audience(self):
        data,now=fixture();campaign=data["campaigns"][0]
        e=co.snapshot_from(data,campaign,date(2026,1,1),date(2026,1,31),"EUR",None,now)["context"]
        self.assertEqual((e["touchpoints"],e["accounts_touched"],e["first_touch_wins"]),(2,1,1))
        self.assertEqual((e["booked_value_minor"],e["spend_minor"],e["booked_return_pct"]),(150000,30000,400))
        self.assertIsNone(e["prior_period"])
        self.assertEqual(e["audience"]["assessed_accounts"],1)
        self.assertEqual(e["audience"]["approved_target_accounts"],0)
        self.assertNotIn("review_budget_allocation",e["allowed_actions"])
        market=co.snapshot_from(data,campaign,date(2026,1,1),date(2026,1,31),"EUR","DK",now)["context"]
        self.assertIsNone(market["spend_minor"])
        self.assertEqual(market["priority"],"evidence_needed")
    def test_structured_action_constraints_and_transfer(self):
        c=context();c.update(co.actions(c));answer={"action":"review_budget_allocation","rationale":"Recorded negative return proxy.","next_steps":"Investigate current allocation before any budget change.","due_days":7}
        with patch.object(ai_icp,"structured",return_value=answer) as model:
            self.assertEqual(ai_campaign.generate(c),answer)
            self.assertEqual(model.call_args.args[1],c)
        with self.assertRaises(ai_icp.AIError): ai_campaign.validate({**answer,"action":"increase_budget"},c)
        with self.assertRaises(ai_icp.AIError): ai_campaign.validate({**answer,"due_days":60},c)
