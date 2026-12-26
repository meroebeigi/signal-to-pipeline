"""Regression checks for the research-only Model Lab catalog and its evidence."""
import hashlib
import json
from pathlib import Path
import unittest

from analysis.v2.eligibility import EligibilityGuard, EligibilityError, ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ModelLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=json.loads((ROOT/"models/v2/research-registry.json").read_text())
        cls.cards=cls.catalog["experiments"]
        cls.guard=EligibilityGuard(ROOT)

    def test_ui_catalog_matches_reviewed_registry(self):
        script=(ROOT/"prototype/model-lab-data.js").read_text()
        self.assertTrue(script.startswith("window.MODEL_LAB_CATALOG = "))
        self.assertEqual(json.loads(script.removeprefix("window.MODEL_LAB_CATALOG = ").strip().removesuffix(";")),
                         self.catalog)
        self.assertEqual(len(self.cards),12)
        self.assertEqual(len({card["id"] for card in self.cards}),len(self.cards))

    def test_evidence_and_contract_fingerprints(self):
        for card in self.cards:
            with self.subTest(card=card["id"]):
                self.assertFalse(card["operational"])
                for evidence in [card["evaluation"],card["chart"],*(
                    e[k] for e in card["explanations"] for k in ("global","chart"))]:
                    path=(ROOT/evidence["path"]).resolve()
                    self.assertTrue(path.is_relative_to(ROOT/"analysis/results/v2"))
                    self.assertEqual(digest(path),evidence["sha256"])
                if card["status"]=="blocked":
                    self.assertIsNone(card["artifact"])
                    self.assertFalse(card["explanations"])
                    with self.assertRaises(EligibilityError):
                        self.guard.authorize_contract(card["source_id"],card["contract_id"])
                    continue
                source=self.guard.sources[card["source_id"]]
                contract=source["contracts"][card["contract_id"]]
                self.assertTrue(contract["enabled"])
                self.assertTrue(set(card["features"]).issubset(contract["features"]))
                self.assertEqual(hashlib.sha256(json.dumps(contract,sort_keys=True).encode()).hexdigest(),
                                 card["contract_sha256"])
                for file, fingerprint in card["input_fingerprints"].items():
                    self.assertEqual(source["audited_inputs"][file]["sha256"],fingerprint)
                for artifact in [card["artifact"],*card.get("additional_artifacts",[])]:
                    self.assertTrue(artifact["local_only"])
                    path=(ROOT/artifact["path"]).resolve()
                    self.assertTrue(path.is_relative_to(ROOT/"data/processed"))
                    if path.exists():
                        self.assertEqual(digest(path),artifact["sha256"])
                with self.assertRaises(EligibilityError):
                    self.guard.authorize_source(card["source_id"],"operational")

    def test_local_examples_are_additive_when_available(self):
        record=self.catalog["local_explanations"]
        path=(ROOT/record["file"]).resolve()
        self.assertTrue(path.is_relative_to(ROOT/"data/processed/model-lab"))
        if not path.exists():
            self.skipTest("Individual examples are deliberately local-only")
        self.assertEqual(digest(path),record["sha256"])
        data=json.loads(path.read_text())
        keys={item["id"] for card in self.cards for item in card["explanations"]}
        self.assertEqual(set(data),keys)
        for key,explanation in data.items():
            for case in explanation["examples"]:
                with self.subTest(explanation=key,case=case["label"]):
                    reconstructed=case["baseline"]+sum(v["contribution"] for v in case["contributions"])
                    self.assertAlmostEqual(reconstructed,case["output"],delta=max(1e-4,abs(case["output"])*2e-6))

    def test_operational_serving_registry_has_no_research_artifacts(self):
        active=json.loads((ROOT/"models/v2/registry.json").read_text())
        self.assertEqual(active["models"],[])
