"""Request contracts and catalog consistency tests. Structural fixtures only."""
import json
from pathlib import Path
import unittest
from uuid import UUID

from pydantic import ValidationError
from analysis.v2.eligibility import EligibilityGuard, EligibilityError, ROOT
from database.v2.catalog_seed import render_catalog
from database.v2.contracts import COMMAND_ADAPTER, contract_fingerprint, TrustedContext, validate_command


def uid(number):
    return str(UUID(int=number))


class DatabaseContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = EligibilityGuard()

    def context(self, mode='benchmark'):
        return {'workspace_id':uid(1),'brand_id':uid(2) if mode=='operational' else None,'actor_id':uid(3),'mode':mode}

    def payload(self, kind, mode='benchmark', **fields):
        return {'kind':kind,'schema_version':'2.0',**self.context(mode),**fields}

    def validate(self, payload):
        return validate_command(payload,self.context(payload['mode']),self.guard)

    def test_schema_and_source_catalog_are_reproducible(self):
        location=ROOT/'database/v2'
        expected={'$schema':'https://json-schema.org/draft/2020-12/schema','$id':'urn:signal-to-pipeline:command:v2',**COMMAND_ADAPTER.json_schema()}
        self.assertEqual(json.loads((location/'data-contracts-v2.schema.json').read_text(encoding='utf-8')),expected)
        self.assertEqual((location/'002_seed_audited_catalog.sql').read_text(encoding='utf-8'),render_catalog(self.guard))
        self.assertEqual(render_catalog(self.guard).count('INSERT INTO stp.source_catalog'),8)
        self.assertEqual(render_catalog(self.guard).count('INSERT INTO stp.source_files'),26)
        self.assertEqual(render_catalog(self.guard).count('INSERT INTO stp.feature_contracts'),4)

    def test_benchmark_import_requires_registered_source_and_matching_file(self):
        source='uci_iranian_churn'; file=self.guard.file_record(source,'customers')
        command=self.payload('import',source_id=source,source_authorization_id=uid(4),origin='csv',file_id='customers',file_sha256=file['sha256'],idempotency_key='fixture')
        self.assertEqual(self.validate(command).file_id,'customers')
        with self.assertRaises(EligibilityError): self.validate({**command,'file_sha256':'0'*64})
        with self.assertRaises(EligibilityError): self.validate({**command,'source_id':'synthetic_saas_churn'})
        with self.assertRaises(ValidationError): self.validate({**command,'origin':'manual'})

    def test_authenticated_scope_cannot_be_substituted(self):
        command=self.payload('outreach_review','operational',draft_id=uid(4),contact_id=uid(5),channel='email',decision='approved',reason='fixture',reviewed_at='2024-01-01T10:00:00Z')
        for field in ('workspace_id','brand_id','actor_id'):
            with self.subTest(field=field), self.assertRaises(EligibilityError):
                validate_command({**command,field:uid(99)},self.context('operational'),self.guard)
        with self.assertRaises(ValidationError): self.validate({**command,'undocumented_field':True})

    def test_pending_operational_source_is_denied(self):
        command=self.payload('account_upsert','operational',name='inert test fixture',source_id='authorized_company_data',source_authorization_id=uid(4))
        with self.assertRaises(EligibilityError): self.validate(command)

    def test_feature_contract_requires_exact_schema_and_cutoff(self):
        source='uci_iranian_churn'; contract='telecom_churn_9month'; reviewed=self.guard.authorize_contract(source,contract)
        command=self.payload('feature_snapshot',source_id=source,source_authorization_id=uid(4),contract_id=contract,
            schema_sha256=contract_fingerprint(self.guard,source,contract,'benchmark'),benchmark_record_id=uid(5),
            observed_through='2024-01-01T00:00:00Z',cutoff_at='2024-01-02T00:00:00Z',feature_values={f:None for f in reviewed['features']},lineage_ref='test fixture')
        self.assertEqual(self.validate(command).contract_id,contract)
        with self.assertRaises(EligibilityError): self.validate({**command,'feature_values':{**command['feature_values'],'Churn':0}})
        with self.assertRaises(EligibilityError): self.validate({**command,'schema_sha256':'b'*64})
        with self.assertRaises(EligibilityError): self.validate({**command,'feature_values':{**command['feature_values'],'Seconds of Use':'not numeric'}})
        with self.assertRaises(ValidationError): self.validate({**command,'observed_through':'2024-01-03T00:00:00Z'})
        with self.assertRaises(ValidationError): self.validate({**command,'account_id':uid(6)})

    def test_prediction_requires_approved_registry_model(self):
        source='uci_iranian_churn'; contract='telecom_churn_9month'
        command=self.payload('prediction',source_id=source,source_authorization_id=uid(4),contract_id=contract,
            schema_sha256=contract_fingerprint(self.guard,source,contract,'benchmark'),snapshot_id=uid(5),model_version_id=uid(6),registry_model_id='legacy',target_name='Churn',result={},predicted_at='2024-01-01T00:00:00Z')
        with self.assertRaises(EligibilityError): self.validate(command)

    def test_permission_and_dispatch_require_exact_context(self):
        dispatch=self.payload('outreach_dispatch','operational',draft_id=uid(4),contact_id=uid(5),channel='email',review_id=uid(6),permission_event_id=uid(7),delivery_mode='provider',connection_id=uid(8),idempotency_key='fixture')
        self.assertEqual(self.validate(dispatch).connection_id,UUID(uid(8)))
        with self.assertRaises(ValidationError): self.validate({**dispatch,'channel':'whatsapp'})
        with self.assertRaises(ValidationError): self.validate({**dispatch,'review_id':None})
        with self.assertRaises(ValidationError): self.validate({**dispatch,'delivery_mode':'manual'})
        permission=self.payload('permission_event','operational',contact_id=uid(4),source_id='authorized_company_data',source_authorization_id=uid(5),channel='email',state='eligible',evidence_ref='fixture',occurred_at='2024-01-02T00:00:00Z',expires_at='2024-01-01T00:00:00Z')
        with self.assertRaises(ValidationError): self.validate(permission)

    def workflow(self, nodes, edges):
        return self.payload('workflow_version','operational',workflow_key=uid(4),version=1,name='test fixture',graph={'nodes':nodes,'edges':edges})

    def test_workflow_requires_approval_after_latest_draft(self):
        trigger={'id':'start','kind':'trigger','event_type':'fixture'}
        draft={'id':'draft','kind':'ai_draft','channel':'email'}
        approval={'id':'review','kind':'human_approval','review_type':'outreach'}
        send={'id':'send','kind':'enqueue_outreach','channel':'email'}
        def edges(keys): return [{'source':a,'target':b} for a,b in zip(keys,keys[1:])]
        approved=self.workflow([trigger,draft,approval,send],edges(['start','draft','review','send']))
        self.assertEqual(len(self.validate(approved).graph.nodes),4)
        for nodes,keys in [([trigger,draft,send],['start','draft','send']),([trigger,approval,draft,send],['start','review','draft','send'])]:
            with self.assertRaises(ValidationError): self.validate(self.workflow(nodes,edges(keys)))

    def test_workflow_rejects_bypass_cycle_and_arbitrary_nodes(self):
        nodes=[{'id':'start','kind':'trigger','event_type':'fixture'},{'id':'branch','kind':'condition','field':'fixture','operator':'eq','value':True},
               {'id':'approval','kind':'human_approval','review_type':'outreach'},{'id':'send','kind':'enqueue_outreach','channel':'email'}]
        edges=[{'source':'start','target':'branch'},{'source':'branch','target':'approval','branch':'true'},{'source':'branch','target':'send','branch':'false'},{'source':'approval','target':'send'}]
        with self.assertRaises(ValidationError): self.validate(self.workflow(nodes,edges))
        with self.assertRaises(ValidationError): self.validate(self.workflow([nodes[0],{'id':'bad','kind':'execute_shell'}],[{'source':'start','target':'bad'}]))
        with self.assertRaises(ValidationError): self.validate(self.workflow([nodes[0],{'id':'a','kind':'delay','seconds':1},{'id':'b','kind':'delay','seconds':1}],[{'source':'start','target':'a'},{'source':'a','target':'b'},{'source':'b','target':'a'}]))

    def test_dry_run_and_live_run_boundaries(self):
        run=self.payload('workflow_run','operational',version_id=uid(4),run_mode='dry_run',trigger_event_id=uid(5),idempotency_key='fixture')
        self.assertEqual(self.validate(run).run_mode,'dry_run')
        with self.assertRaises(ValidationError): self.validate({**run,'run_mode':'live'})
        step=self.payload('workflow_step','operational',run_id=uid(4),run_mode='dry_run',node_key='test',attempt=1,operation='fixture',side_effect=True,outcome={})
        with self.assertRaises(ValidationError): self.validate(step)

    def test_ai_output_and_draft_require_generation_provenance(self):
        result=self.payload('ai_generation_result','operational',ai_run_id=uid(4),status='completed',finished_at='2024-01-02T00:00:00Z')
        with self.assertRaises(ValidationError): self.validate(result)
        self.assertEqual(self.validate({**result,'output_ref':'inert fixture','output_sha256':'a'*64}).status,'completed')
        draft=self.payload('outreach_draft','operational',draft_group=uid(4),revision=1,contact_id=uid(5),channel='email',body='constraint fixture',supporting_evidence_ref='fixture',author_kind='ai',generator_ref='fixture')
        with self.assertRaises(ValidationError): self.validate(draft)
        self.assertEqual(self.validate({**draft,'ai_run_id':uid(6)}).ai_run_id,UUID(uid(6)))

    def test_handoff_requires_valid_sla(self):
        handoff=self.payload('handoff_request','operational',opportunity_id=uid(4),trigger_event_id=uid(5),assigned_to=uid(6),team='sales',assigned_at='2024-01-02T00:00:00Z',due_at='2024-01-01T00:00:00Z')
        with self.assertRaises(ValidationError): self.validate(handoff)

    def test_provider_dispatch_completion_requires_actual_evidence(self):
        result=self.payload('outreach_dispatch_result','operational',dispatch_id=uid(4),delivery_mode='provider',state='sent',sent_at='2024-01-03T00:00:00Z')
        with self.assertRaises(ValidationError): self.validate(result)
        self.assertEqual(self.validate({**result,'provider_event_id':uid(5),'external_message_id':'fixture'}).state,'sent')

    def test_forecast_points_do_not_accept_invalid_intervals(self):
        forecast=self.payload('forecast_point','operational',prediction_id=uid(4),period_start='2024-01-01',period_end='2024-01-31',metric='fixture',estimate='2',lower_bound='3',upper_bound='4')
        with self.assertRaises(ValidationError): self.validate(forecast)

    def test_dates_and_minor_units_require_structurally_valid_values(self):
        spend=self.payload('campaign_spend','operational',source_id='authorized_company_data',source_authorization_id=uid(4),campaign_id=uid(5),external_key='test',period_start='2024-02-01',period_end='2024-01-01',amount_minor=0,currency='EUR')
        with self.assertRaises(ValidationError): self.validate(spend)
        with self.assertRaises(ValidationError): self.validate({**spend,'period_end':'2024-02-02','amount_minor':1.5})
        with self.assertRaises(ValidationError): self.validate({**spend,'period_end':'2024-02-02','currency':'eur'})


if __name__ == '__main__':
    unittest.main()
