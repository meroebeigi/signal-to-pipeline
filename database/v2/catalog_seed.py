"""Generate the initial PostgreSQL catalog migration from reviewed v2 metadata only."""
from pathlib import Path
import json
from analysis.v2.eligibility import EligibilityGuard
from database.v2.contracts import contract_fingerprint

PUBLISHERS = {'olist_funnel':'Olist','olist_ecommerce':'Olist','uci_bank_marketing':'UCI Machine Learning Repository',
              'uci_online_shoppers':'UCI Machine Learning Repository','uci_iranian_churn':'UCI Machine Learning Repository','kkbox':'KKBOX Group / Kaggle',
              'cfpb_complaint_text':'CFPB / Hvitfeldt and Silge archival extract','uci_sms_spam':'UCI Machine Learning Repository'}
WINDOWS = {
    'campaign_response_pre_contact': ('Historical pre-contact context and previous campaign history', 'Observed campaign term-deposit response'),
    'purchase_arrival_context': ('Historical context at session arrival', 'Purchase observed by session end'),
    'purchase_session_summary': ('Retrospective session summary; no early-session claim', 'Purchase observed by session end'),
    'telecom_churn_9month': ('First nine months observed', 'Customer state at month twelve'),
}


def sql_string(value):
    return "'" + str(value).replace("'", "''") + "'"


def insert(table, columns, values):
    return f'INSERT INTO stp.{table} ({", ".join(columns)}) VALUES ({", ".join(values)});'


def render_catalog(guard=None):
    guard = guard if guard is not None else EligibilityGuard()
    lines = ['-- Generated from the reviewed data eligibility registry. Metadata only.',
             '-- No source authorization, workspace, user, customer record or model is created.', 'BEGIN;']
    for source_id, record in guard.sources.items():
        if 'benchmark' not in record.get('allowed_modes', []):
            continue
        source = guard.authorize_source(source_id, 'benchmark')
        context = source.get('join_context', source_id)
        values = [source_id,'benchmark',context,'approved',PUBLISHERS[source_id],source['source'],source['publisher_license'],source['audit_document']]
        lines.append(insert('source_catalog',['source_id','mode','context_key','eligibility','publisher','source_uri','license_terms','audit_reference'],list(map(sql_string,values))))
        for file_id, file in source['audited_inputs'].items():
            lines.append(insert('source_files',['source_id','mode','file_id','content_sha256','bytes','storage_ref'],
                [*map(sql_string,[source_id,'benchmark',file_id,file['sha256']]),str(file['bytes']),sql_string('data/'+file['path'])]))
        for contract_id, contract in source['contracts'].items():
            if contract.get('enabled') is not True or contract.get('kind') == 'derived_research':
                continue
            contract = guard.authorize_contract(source_id,contract_id,'benchmark')
            feature_window,outcome_window = WINDOWS[contract_id]
            values = [source_id,'benchmark',contract_id,contract_fingerprint(guard,source_id,contract_id,'benchmark'),'enabled',
                      json.dumps(contract['features'],ensure_ascii=False),contract['target'],feature_window,outcome_window,contract['split_policy']]
            lines.append(insert('feature_contracts',['source_id','mode','contract_id','schema_sha256','status','features','target_name','feature_window','outcome_window','split_policy'],list(map(sql_string,values))))
    lines.append('COMMIT;')
    return '\n'.join(lines)+'\n'


if __name__ == '__main__':
    destination = Path(__file__).with_name('002_seed_audited_catalog.sql')
    destination.write_text(render_catalog(),encoding='utf-8')
    print(destination)
