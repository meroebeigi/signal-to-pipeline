"""Readiness reporting cannot approve a source or infer a completed pilot."""
import unittest
from scripts.check_operational_readiness import readiness
from scripts.verify_core_mvp import recorded_report


class OperationalReadinessTests(unittest.TestCase):
    def test_recorded_report_is_explicitly_not_live(self):
        report=readiness(recorded_report())
        self.assertEqual(report["evidence_basis"],"recorded_snapshot_not_current")
        self.assertEqual(report["overall"],"pilot_not_validated")

    def test_visible_source_and_registry_do_not_prove_pilot(self):
        snapshot={**recorded_report(),"operational_model_registry_entries_current":1}
        live={"operational_source_grants_active":1,"modules":{"M1":{"account_visible":True}}}
        report=readiness(snapshot,live)
        self.assertEqual(report["overall"],"pilot_not_validated")
        self.assertEqual(report["gates"]["operational_model_approval"]["status"],"registry_entries_require_scope_validation")
        self.assertFalse(report["external_outreach_performed"])

    def test_zero_current_source_is_not_overridden_by_recorded_snapshot(self):
        snapshot={**recorded_report(),"active_source_grants":9,"operational_accounts":9}
        report=readiness(snapshot,{"operational_source_grants_active":0,"modules":{"M1":{"account_visible":False}}})
        self.assertEqual(report["gates"]["operational_source"]["status"],"needs_authorization")
        self.assertEqual(report["gates"]["real_company_crm"]["status"],"no_accounts_observed")


if __name__=="__main__":
    unittest.main()
