"""Read-only UCI Iranian Churn provenance, quality and eligibility audit.

Run: python analysis/v2/audit_iranian_churn.py
Reports are aggregate only; source files are never modified.
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw/iranian-churn'
OUT = ROOT / 'analysis/results/v2/iranian-churn-audit'
FILE = 'Customer Churn.csv'
ZIP_HASH = '696c3a1812267980751f30d19193a1b430ac4ad76172bb089e664c96813ead66'
CSV_HASH = '90d5fb6bd1630cd4de4b4d28fcf8b4cb92a8f6ab7484605b0799d47386f7dbe1'
COLUMNS = ['Call  Failure', 'Complains', 'Subscription  Length', 'Charge  Amount', 'Seconds of Use',
           'Frequency of use', 'Frequency of SMS', 'Distinct Called Numbers', 'Age Group', 'Tariff Plan',
           'Status', 'Age', 'Customer Value', 'Churn']
BASELINE = COLUMNS[:8] + ['Tariff Plan']


def digest(content):
    return hashlib.sha256(content).hexdigest()


def load_source():
    archive = (RAW / 'source.zip').read_bytes()
    if digest(archive) != ZIP_HASH:
        raise ValueError('Source ZIP fingerprint changed')
    with ZipFile(BytesIO(archive)) as source:
        if source.testzip() is not None or source.namelist() != [FILE]:
            raise ValueError('Unexpected archive contents')
        content = source.read(FILE)
    if digest(content) != CSV_HASH or (RAW / FILE).read_bytes() != content:
        raise ValueError('Extracted CSV differs from audited archive member')
    frame = pd.read_csv(BytesIO(content))
    if frame.shape != (3150, 14) or list(frame.columns) != COLUMNS:
        raise ValueError('Unexpected source shape or schema')
    if set(frame.Churn.unique()) != {0, 1}:
        raise ValueError('Unexpected target labels')
    manifest = {'publisher': 'UCI Machine Learning Repository', 'dataset_doi': '10.24432/C5JW3Z',
                'publisher_url': 'https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset',
                'publisher_license': 'CC BY 4.0', 'donated': '2020-04-08', 'archive_sha256': digest(archive),
                'archive_bytes': len(archive), 'member': FILE, 'member_sha256': digest(content),
                'member_bytes': len(content), 'local_extracted_match': True}
    return frame, manifest


def summarize(frame):
    exact = frame.duplicated()
    unique = frame.loc[~exact]
    result = {'rows': len(frame), 'columns': len(frame.columns), 'input_features': len(frame.columns)-1,
              'missing_cells': int(frame.isna().sum().sum()), 'positive': int(frame.Churn.sum()),
              'negative': int(frame.Churn.eq(0).sum()), 'positive_pct': round(100*frame.Churn.mean(), 4),
              'exact_duplicate_rows_after_first': int(exact.sum()),
              'rows_in_exact_duplicate_groups': int(frame.duplicated(keep=False).sum()),
              'duplicate_positive_rows_after_first': int((exact & frame.Churn.eq(1)).sum()),
              'deduplicated_rows': len(unique), 'deduplicated_positive': int(unique.Churn.sum()),
              'deduplicated_positive_pct': round(100*unique.Churn.mean(), 4),
              'negative_numeric_cells': int(frame.lt(0).sum().sum()),
              'charge_amount_outside_documented_0_to_9': int((~frame['Charge  Amount'].between(0,9)).sum()),
              'distinct_called_numbers_greater_than_calls': int(frame['Distinct Called Numbers'].gt(frame['Frequency of use']).sum()),
              'zero_calls_positive_seconds': int((frame['Frequency of use'].eq(0) & frame['Seconds of Use'].gt(0)).sum()),
              'positive_calls_zero_seconds': int((frame['Frequency of use'].gt(0) & frame['Seconds of Use'].eq(0)).sum()),
              'zero_customer_value': int(frame['Customer Value'].eq(0).sum()),
              'age_group_multiple_age_values': int(frame.groupby('Age Group').Age.nunique().gt(1).sum()),
              'age_multiple_group_values': int(frame.groupby('Age')['Age Group'].nunique().gt(1).sum())}
    for name, valid in [('Complains', {0,1}), ('Tariff Plan', {1,2}), ('Status', {1,2}), ('Age Group', {1,2,3,4,5})]:
        result[f'{name}_outside_documented_codes'] = int((~frame[name].isin(valid)).sum())
    return result


def columns(frame):
    return [{'field': name, 'dtype': str(values.dtype), 'null_count': int(values.isna().sum()),
             'distinct': int(values.nunique()), 'zero_count': int(values.eq(0).sum()),
             'minimum': values.min(), 'median': values.median(), 'maximum': values.max()}
            for name, values in frame.items()]


def signatures(frame):
    reports = []
    for contract, features in [('all_13_inputs_diagnostic', COLUMNS[:-1]), ('conservative_9_inputs', BASELINE),
                               ('conservative_plus_status', BASELINE + ['Status'])]:
        groups = frame.groupby(features, dropna=False).Churn.agg(rows='size', outcomes='nunique')
        repeated = groups.rows.gt(1)
        conflicts = groups.outcomes.gt(1)
        reports.append({'contract': contract, 'features': len(features), 'distinct_signatures': len(groups),
                        'rows_in_repeated_signatures': int(groups.loc[repeated,'rows'].sum()),
                        'repeated_rows_after_first': int((groups.rows-1).sum()),
                        'conflicting_outcome_signatures': int(conflicts.sum()),
                        'rows_in_conflicting_signatures': int(groups.loc[conflicts,'rows'].sum())})
    return reports


def segment_rates(frame):
    output = []
    for feature in ['Complains', 'Status', 'Tariff Plan', 'Age Group', 'Charge  Amount']:
        grouped = frame.groupby(feature).Churn.agg(rows='size', churned='sum').reset_index()
        for category, rows, churned in grouped.itertuples(index=False, name=None):
            output.append({'feature': feature, 'category': int(category), 'customers': int(rows),
                           'churned': int(churned), 'churn_pct': round(100*churned/rows,4)})
    return output


def main():
    frame, manifest = load_source()
    OUT.mkdir(parents=True, exist_ok=True)
    summary = summarize(frame)
    signature_report = signatures(frame)
    for filename, rows in [('column_quality.csv', columns(frame)), ('feature_signature_quality.csv', signature_report),
                           ('segment_churn.csv', segment_rates(frame))]:
        pd.DataFrame(rows).to_csv(OUT / filename, index=False)
    for filename, data in [('provenance_manifest.json', manifest), ('audit_summary.json', summary)]:
        (OUT / filename).write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
    print(pd.DataFrame(signature_report).to_string(index=False))
    print(pd.DataFrame(segment_rates(frame)).to_string(index=False))


if __name__ == '__main__':
    main()
