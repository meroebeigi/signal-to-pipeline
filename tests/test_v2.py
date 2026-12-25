"""Policy and contract checks; no invented business records or synthetic fixtures."""
import json
import unittest
from signal_pipeline.data import approved, catalog, REPORTS, archive_path
from signal_pipeline.api import models, workspace_exists
from fastapi import HTTPException


class PolicyTests(unittest.TestCase):
    def test_ineligible_datasets_are_blocked(self):
        for name in ("bitext","x-education","kkbox","ga4","real-intent","unregistered"):
            with self.assertRaises(ValueError):
                approved(name)

    def test_olist_only_shared_workspace(self):
        from collections import Counter
        counts=Counter(x["workspace"] for x in catalog() if x["status"]=="approved")
        self.assertEqual({k:v for k,v in counts.items() if v>1},{"olist":2})

    def test_report_registry_is_source_scoped(self):
        for entry in catalog():
            workspace=entry["workspace"]
            if workspace:
                for record in models(workspace):
                    self.assertEqual(record["workspace"],workspace)
                    self.assertEqual(approved(record["dataset"])["workspace"],workspace)

    def test_unknown_workspace_rejected(self):
        with self.assertRaises(HTTPException):
            workspace_exists("unregistered")

    def test_registry_matches_audit_if_present(self):
        if not (REPORTS/"model_registry.json").exists():
            self.skipTest("Training not yet run")
        audit={d["id"]:d for d in json.loads((REPORTS/"dataset_audit.json").read_text())}
        registry=json.loads((REPORTS/"model_registry.json").read_text())
        self.assertEqual(registry["policy"],"real_observed_data_only")
        for model in registry["models"]:
            self.assertEqual(model["archive_sha256"],audit[model["dataset"]]["sha256"])
            self.assertEqual(approved(model["dataset"])["workspace"], model["workspace"])


class WorkflowContractTests(unittest.TestCase):
    def test_follow_up_needs_its_own_approval(self):
        from signal_pipeline.workflows import WorkflowDefinition
        from pydantic import ValidationError
        kinds=["trigger","draft_message","human_approval","lemlist_handoff","draft_follow_up","lemlist_handoff"]
        definition={"name":"Approval policy check","steps":[{"id":str(i),"kind":k} for i,k in enumerate(kinds)]}
        with self.assertRaises(ValidationError):
            WorkflowDefinition.model_validate(definition)

    def test_approval_workflow_contract(self):
        from signal_pipeline.workflows import WorkflowDefinition
        kinds=["trigger","apollo_discover","clay_enrich","evaluate_fit","draft_message","human_approval","lemlist_handoff"]
        definition={"name":"Approved prospecting workflow","steps":[{"id":str(i),"kind":k} for i,k in enumerate(kinds)]}
        self.assertEqual(len(WorkflowDefinition.model_validate(definition).steps),7)

if __name__=="__main__":
    unittest.main()
