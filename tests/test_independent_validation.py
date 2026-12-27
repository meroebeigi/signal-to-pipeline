import unittest
from unittest.mock import patch
import pandas as pd
from analysis.v2.independent_validation import input_archive, unique_external
from analysis.v2.eligibility import EligibilityError, EligibilityGuard


class IndependentValidationTests(unittest.TestCase):
    def test_external_contract_deny_by_default(self):
        for source,contract in [("uci_youtube_spam","retail_native_method_reproduction"),
                                ("unknown","sms_spam_cross_channel")]:
            with self.assertRaises(EligibilityError), input_archive(source,contract):
                pass
        for source in ["uci_youtube_spam","uci_online_retail"]:
            with self.assertRaises(EligibilityError):
                EligibilityGuard().authorize_source(source,"operational")

    def test_normalization_and_overlap_exclusion(self):
        frame=pd.DataFrame({"content":["Known","known!","Unique","unique!","Conflict","conflict!","123","!!!"],
                            "label":["ham","ham","spam","spam","ham","spam","ham","ham"]})
        data,audit=unique_external(frame,{"known"})
        self.assertEqual(audit["original_corpus_overlap"],2)
        self.assertEqual(audit["conflicting_rows"],2)
        self.assertEqual(audit["duplicate_rows"],1)
        self.assertEqual(audit["empty"],1)
        self.assertEqual(len(data),2)

    def test_hash_gate_stops_before_archive(self):
        with patch("analysis.v2.independent_validation.verified_file",side_effect=EligibilityError("tampered")):
            with self.assertRaises(EligibilityError), input_archive("uci_youtube_spam","sms_spam_cross_channel"):
                pass

    def test_model_lab_displays_only_matching_aggregate_evidence(self):
        from backend.model_routes import independent_evidence
        from backend.research_models import catalog
        cards={c["id"]:c for c in catalog()[0]["experiments"]}
        self.assertEqual(independent_evidence(cards["sms"])["status"],"frozen cross-channel transfer")
        self.assertEqual(len(independent_evidence(cards["sms"])["metrics"]),4)
        self.assertEqual(independent_evidence(cards["iranian"])["metrics"],[])
        changed={**cards["sms"],"artifact":{"sha256":"0"*64}}
        self.assertEqual(independent_evidence(changed)["status"],"verification_required")