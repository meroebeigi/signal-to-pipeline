"""Read-only UCI Online Shoppers provenance and eligibility audit.

Run: python analysis/v2/audit_online_shoppers.py
Only aggregate diagnostics are written. Raw records stay local.
"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw/online-shoppers'
OUT = ROOT / 'analysis/results/v2/online-shoppers-audit'
ARCHIVE_HASH = '2972e6184d3ad7beaaa831d9fc2b059dc3ee29df69d1ec593c466a5cd8485d14'
CSV_HASH = 'b3055ee355f59134d851d32641183cb4a8b45def7124d2f50442a042f358e0d9'
SOURCE_FILE = 'online_shoppers_intention.csv'
PAGE_COUNTS = ['Administrative', 'Informational', 'ProductRelated']
DURATIONS = [name + '_Duration' for name in PAGE_COUNTS]
CONTEXT = ['SpecialDay', 'Month', 'OperatingSystems', 'Browser', 'Region', 'TrafficType', 'VisitorType', 'Weekend']
ANALYTICS = ['BounceRates', 'ExitRates', 'PageValues']
CATEGORICAL = ['Month', 'OperatingSystems', 'Browser', 'Region', 'TrafficType', 'VisitorType', 'Weekend', 'Revenue']
COLUMNS = ['Administrative', 'Administrative_Duration', 'Informational', 'Informational_Duration',
           'ProductRelated', 'ProductRelated_Duration', *ANALYTICS, *CONTEXT, 'Revenue']
MONTH_ORDER = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'June', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def digest(content):
    return hashlib.sha256(content).hexdigest()


def load_source():
    archive = (RAW / 'source.zip').read_bytes()
    if digest(archive) != ARCHIVE_HASH:
        raise ValueError('Archive differs from the audited fingerprint')
    with ZipFile(BytesIO(archive)) as source:
        if source.testzip() is not None or source.namelist() != [SOURCE_FILE]:
            raise ValueError('Unexpected archive contents')
        content = source.read(SOURCE_FILE)
    if digest(content) != CSV_HASH or (RAW / SOURCE_FILE).read_bytes() != content:
        raise ValueError('Extracted CSV differs from audited archive member')
    frame = pd.read_csv(BytesIO(content))
    if frame.shape != (12330, 18) or list(frame.columns) != COLUMNS:
        raise ValueError('Unexpected dataset shape or schema')
    if frame.Revenue.dtype != bool or frame.Weekend.dtype != bool:
        raise ValueError('Unexpected Boolean labels or weekend values')
    if frame.isna().any().any():
        raise ValueError('Source now contains missing values')
    manifest = {
        'publisher': 'UCI Machine Learning Repository',
        'dataset_doi': '10.24432/C5F88Q',
        'publisher_url': 'https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset',
        'publisher_license': 'CC BY 4.0', 'donated': '2018-08-30',
        'archive_sha256': digest(archive), 'archive_bytes': len(archive),
        'member': SOURCE_FILE, 'member_sha256': digest(content), 'member_bytes': len(content),
        'local_extracted_match': True,
    }
    return frame, manifest


def profile(frame):
    columns, categories = [], []
    for name in frame.columns:
        series = frame[name]
        categorical = name in CATEGORICAL
        columns.append({'field': name, 'dtype': str(series.dtype), 'role': 'categorical' if categorical else 'numeric',
                        'null_count': int(series.isna().sum()), 'distinct': int(series.nunique()),
                        'zero_count': int(series.eq(0).sum()) if not categorical else None,
                        'minimum': series.min() if not categorical else None,
                        'median': series.median() if not categorical else None,
                        'maximum': series.max() if not categorical else None})
        if categorical:
            for category, count in series.value_counts().items():
                categories.append({'field': name, 'category': str(category), 'count': int(count)})
    return columns, categories


def quality_checks(frame):
    checks = {'rows': len(frame), 'columns': len(frame.columns), 'input_features': len(frame.columns)-1,
              'missing_cells': int(frame.isna().sum().sum()),
              'positive': int(frame.Revenue.sum()), 'negative': int((~frame.Revenue).sum()),
              'positive_pct': round(100*frame.Revenue.mean(), 4),
              'exact_duplicate_rows_after_first': int(frame.duplicated().sum()),
              'rows_in_exact_duplicate_groups': int(frame.duplicated(keep=False).sum()),
              'duplicate_positive_rows_after_first': int((frame.duplicated() & frame.Revenue).sum()),
              'unexpected_month_values': int((~frame.Month.isin(MONTH_ORDER)).sum()),
              'missing_month_categories': [m for m in MONTH_ORDER if m not in frame.Month.unique()],
              'negative_count_or_duration_rows': int((frame[PAGE_COUNTS + DURATIONS] < 0).any(axis=1).sum()),
              'noninteger_count_rows': int((frame[PAGE_COUNTS] % 1 != 0).any(axis=1).sum()),
              'invalid_rate_or_special_day_rows': int((~frame[['BounceRates', 'ExitRates', 'SpecialDay']].apply(lambda s: s.between(0, 1))).any(axis=1).sum()),
              'negative_page_value_rows': int(frame.PageValues.lt(0).sum()),
              'bounce_rate_above_exit_rate': int(frame.BounceRates.gt(frame.ExitRates).sum()),
              'all_page_counts_zero': int(frame[PAGE_COUNTS].sum(axis=1).eq(0).sum()),
              'all_page_durations_zero': int(frame[DURATIONS].sum(axis=1).eq(0).sum()),
              'page_value_zero': int(frame.PageValues.eq(0).sum()),
              'page_value_zero_positive': int((frame.PageValues.eq(0) & frame.Revenue).sum()),
              'page_value_positive': int(frame.PageValues.gt(0).sum()),
              'page_value_positive_purchasers': int((frame.PageValues.gt(0) & frame.Revenue).sum())}
    count_checks = []
    for count, duration in zip(PAGE_COUNTS, DURATIONS):
        count_checks.append({'page_category': count,
                             'zero_count_positive_duration': int((frame[count].eq(0) & frame[duration].gt(0)).sum()),
                             'positive_count_zero_duration': int((frame[count].gt(0) & frame[duration].eq(0)).sum())})
    return checks, count_checks


def signature_checks(frame):
    contracts = {'all_17_inputs': COLUMNS[:-1],
                 'session_behavior_and_context_without_analytics': PAGE_COUNTS + DURATIONS + CONTEXT,
                 'arrival_context_only': CONTEXT}
    diagnostics = []
    for contract, fields in contracts.items():
        groups = frame.groupby(fields, dropna=False).Revenue.agg(rows='size', outcomes='nunique')
        repeated = groups.rows.gt(1)
        conflicts = groups.outcomes.gt(1)
        diagnostics.append({'contract': contract, 'input_fields': len(fields), 'distinct_signatures': len(groups),
                            'repeated_rows_after_first': int((groups.rows-1).sum()),
                            'rows_in_repeated_signatures': int(groups.loc[repeated, 'rows'].sum()),
                            'conflicting_outcome_signatures': int(conflicts.sum()),
                            'rows_in_conflicting_signatures': int(groups.loc[conflicts, 'rows'].sum())})
    return diagnostics


def responses(frame):
    reports = []
    for field in ['Month', 'VisitorType', 'Weekend', 'TrafficType']:
        grouped = frame.groupby(field, dropna=False).Revenue.agg(sessions='size', purchases='sum').reset_index()
        for row in grouped.itertuples(index=False, name=None):
            category, sessions, purchases = row
            reports.append({'field': field, 'category': str(category), 'sessions': int(sessions),
                            'purchases': int(purchases), 'purchase_pct': round(100*purchases/sessions, 4)})
    return reports


def main():
    frame, manifest = load_source()
    OUT.mkdir(parents=True, exist_ok=True)
    checks, count_checks = quality_checks(frame)
    columns, categories = profile(frame)
    signatures = signature_checks(frame)
    for filename, rows in [('column_quality.csv', columns), ('category_counts.csv', categories),
                           ('page_consistency.csv', count_checks), ('feature_signature_quality.csv', signatures),
                           ('segment_response.csv', responses(frame))]:
        pd.DataFrame(rows).to_csv(OUT / filename, index=False)
    for filename, data in [('provenance_manifest.json', manifest), ('audit_summary.json', checks)]:
        (OUT / filename).write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(checks, indent=2))
    print(pd.DataFrame(count_checks).to_string(index=False))
    print(pd.DataFrame(signatures).to_string(index=False))


if __name__ == '__main__':
    main()
