"""Eligibility regression checks. Fixtures exercise policy, not ML performance."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from analysis.v2.eligibility import EligibilityError, EligibilityGuard, ROOT, safe_path


class EligibilityTests(unittest.TestCase):
    def setUp(self):
        self.guard = EligibilityGuard()

    def test_denies_every_excluded_pending_and_unknown_source(self):
        denied = {'x_education', 'maven_crm_sales', 'synthetic_saas_churn', 'bitext_intent',
                  'fictional_intent_scenarios', 'ga4_public_obfuscated_demo', 'authorized_company_data', 'unknown_source'}
        for source in denied:
            with self.subTest(source=source), self.assertRaises(EligibilityError):
                self.guard.authorize_source(source)

    def test_operational_mode_has_no_eligible_source(self):
        for source in self.guard.sources:
            with self.subTest(source=source), self.assertRaises(EligibilityError):
                self.guard.authorize_source(source, 'operational')

    def test_rejects_unreviewed_contracts(self):
        cases = [('olist_funnel', 'seller_recorded_win_90d'), ('olist_ecommerce', 'seller_segmentation'),
                 ('olist_ecommerce', 'merchandise_forecasting'), ('kkbox', 'subscription_churn'),
                 ('uci_online_shoppers', 'purchase_live_session'), ('uci_bank_marketing', 'campaign_response_additional'),
                 ('uci_iranian_churn', 'telecom_churn_status_sensitivity'), ('uci_bank_marketing', 'unregistered')]
        for source, contract in cases:
            with self.subTest(source=source, contract=contract), self.assertRaises(EligibilityError):
                self.guard.load_training_data(source, contract)

    def test_olist_derived_research_is_separate_from_active_loading(self):
        for source, contract in [('olist_ecommerce', 'seller_segmentation'),
                                 ('olist_ecommerce', 'customer_segmentation'),
                                 ('olist_ecommerce', 'merchandise_forecasting'),
                                 ('olist_funnel', 'observed_record_linkage_90d'),
                                 ('cfpb_complaint_text', 'credit_card_issue_text'),
                                 ('uci_sms_spam', 'sms_spam_text')]:
            with self.subTest(contract=contract):
                self.assertEqual(self.guard.authorize_derived_research(source, contract)['kind'], 'derived_research')
                with self.assertRaises(EligibilityError):
                    self.guard.load_training_data(source, contract)
        with self.assertRaises(EligibilityError):
            self.guard.authorize_derived_research('olist_funnel', 'seller_recorded_win_90d')

    def test_file_selection_is_exact_and_denies_legacy_paths(self):
        for file in ('../../processed/lead_model_candidates.csv', 'raw/online-shoppers/online_shoppers_intention.csv', 'sessions'):
            with self.subTest(file=file), self.assertRaises(EligibilityError):
                self.guard.inspect_file('uci_bank_marketing', file)
        with self.assertRaises(EligibilityError):
            safe_path(ROOT / 'data', 'raw/../../prototype/index.html', ('raw',))

    def test_documented_relationship_only(self):
        left = ('olist_funnel', 'deals')
        right = ('olist_ecommerce', 'sellers')
        self.assertIn('Partial', self.guard.authorize_relationship(left, right, ['seller_id'])['constraint'])
        self.assertEqual(self.guard.authorize_relationship(right, left, ['seller_id'])['keys'], ['seller_id'])
        for other, keys in [(right, ['mql_id']), (('uci_iranian_churn','customers'), ['seller_id']),
                            (('olist_ecommerce','geolocation'), ['seller_id'])]:
            with self.subTest(other=other, keys=keys), self.assertRaises(EligibilityError):
                self.guard.authorize_relationship(left, other, keys)

    def test_current_model_registry_has_no_approved_artifacts(self):
        loader = Mock()
        for model in ('lead_scoring_cv/fold_1/xgboost.json', 'intent', 'unregistered'):
            with self.subTest(model=model), self.assertRaises(EligibilityError):
                self.guard.load_model(model, 'uci_bank_marketing', 'campaign_response_pre_contact', loader)
        loader.assert_not_called()

    def test_guarded_training_loads_real_source_features_only(self):
        cases = [('uci_bank_marketing','campaign_response_pre_contact',45211,11,{'duration','campaign','contact','y'}),
                 ('uci_online_shoppers','purchase_arrival_context',12330,8,{'PageValues','Administrative','Revenue'}),
                 ('uci_online_shoppers','purchase_session_summary',12330,14,{'PageValues','BounceRates','ExitRates','Revenue'}),
                 ('uci_iranian_churn','telecom_churn_9month',3150,9,{'Status','Age','Age Group','Customer Value','Churn'})]
        for source, contract, rows, features, excluded in cases:
            with self.subTest(source=source, contract=contract):
                record = self.guard.sources[source]['audited_inputs'][self.guard.sources[source]['contracts'][contract]['input']]
                if not (ROOT / 'data' / record['path']).is_file():
                    self.skipTest('Local audited raw files unavailable')
                batch = self.guard.load_training_data(source, contract)
                self.assertEqual(batch.X.shape, (rows, features))
                self.assertFalse(excluded.intersection(batch.X.columns))
                self.assertEqual(len(batch.y), rows)
                self.assertEqual(batch.input_sha256, record['sha256'])

    def model_fixture(self, directory):
        root = Path(directory)
        for relative in ('data/dataset-registry-v2.json', 'docs/phase-1-iranian-churn-data-audit.md'):
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, dest)
        return root

    def test_tampered_file_denied_before_use(self):
        record = self.guard.sources['uci_iranian_churn']['audited_inputs']['customers']
        original = ROOT / 'data' / record['path']
        if not original.is_file():
            self.skipTest('Local audited raw file unavailable')
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as directory:
            root = self.model_fixture(directory)
            changed = root / 'data' / record['path']
            changed.parent.mkdir(parents=True)
            payload = bytearray(original.read_bytes())
            payload[-1] ^= 1  # Corrupt only a disposable integrity-test copy; never load it for training.
            changed.write_bytes(payload)
            with self.assertRaisesRegex(EligibilityError, 'SHA-256 differs'):
                EligibilityGuard(root).load_training_data('uci_iranian_churn','telecom_churn_9month')

    def test_model_approval_validates_contract_evidence_and_artifact_before_loader(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as directory:
            root = self.model_fixture(directory)
            artifact = root / 'models/v2/artifacts/fixture.bin'
            evidence = root / 'analysis/results/v2/fixture/evaluation.json'
            artifact.parent.mkdir(parents=True)
            evidence.parent.mkdir(parents=True)
            artifact.write_bytes(b'INERT TEST ARTIFACT')
            evidence.write_bytes(b'{"test_only": true}')
            source_id, contract_id = 'uci_iranian_churn', 'telecom_churn_9month'
            contract = self.guard.sources[source_id]['contracts'][contract_id]
            source_hash = self.guard.sources[source_id]['audited_inputs'][contract['input']]['sha256']
            def file_record(path):
                return {'path': path.relative_to(root).as_posix(), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
            model = {'id':'fixture','status':'approved','source_id':source_id,'contract_id':contract_id,'mode':'benchmark',
                     'features':contract['features'],'target':contract['target'],'training_input_sha256':source_hash,
                     'artifact':file_record(artifact),'evaluation':file_record(evidence)}
            registry = root / 'models/v2/registry.json'
            def save():
                registry.write_text(json.dumps({'policy_version':'2.0','default':'deny_unregistered_or_incompatible_models','models':[model]}))
            save()
            guard = EligibilityGuard(root)
            # This callback reads an inert test file, never deserializes a model or fits data.
            self.assertEqual(guard.load_model('fixture',source_id,contract_id,lambda stream:stream.read()), artifact.read_bytes())
            loader = Mock()
            model['features'] = [*contract['features'],'Churn']
            save()
            with self.assertRaisesRegex(EligibilityError, 'incompatible'):
                guard.load_model('fixture',source_id,contract_id,loader)
            model['features'] = contract['features']
            model['artifact'] = {'path':'models/lead_scoring/logistic_regression.joblib','sha256':'0'*64}
            save()
            with self.assertRaisesRegex(EligibilityError, 'outside approved store'):
                guard.load_model('fixture',source_id,contract_id,loader)
            model['artifact'] = file_record(artifact)
            save()
            artifact.write_bytes(b'changed test artifact')
            with self.assertRaisesRegex(EligibilityError, 'SHA-256 differs'):
                guard.load_model('fixture',source_id,contract_id,loader)
            loader.assert_not_called()

    def test_legacy_entrypoints_block_before_training_dependencies(self):
        for name in ('prepare_and_explore','customer_segmentation','lead_scoring','lead_scoring_cv','explain_xgboost','intent_classification','plot_eda'):
            with self.subTest(name=name):
                run = subprocess.run([sys.executable,str(ROOT/'analysis'/f'{name}.py')],capture_output=True,text=True,cwd=ROOT)
                self.assertNotEqual(run.returncode,0)
                self.assertIn('Legacy 1.x pipeline disabled',run.stderr)
                self.assertNotIn('ModuleNotFoundError',run.stderr)

    def test_legacy_notebooks_are_read_only_historical_views(self):
        for path in (ROOT/'analysis').glob('*.ipynb'):
            notebook=json.loads(path.read_text(encoding='utf-8'))
            code='\n'.join(''.join(cell['source']) for cell in notebook['cells'] if cell['cell_type']=='code')
            with self.subTest(notebook=path.name):
                for forbidden in ('main()', 'joblib.load', 'torch.load', 'plot_results()', 'load_model('):
                    self.assertNotIn(forbidden,code)


if __name__ == '__main__':
    unittest.main()
