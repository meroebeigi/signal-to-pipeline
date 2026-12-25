"""Read-only UCI Bank Marketing provenance and eligibility audit.

Run from the repository root: python analysis/v2/audit_bank_marketing.py
The outputs contain aggregate statistics and file fingerprints only.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / 'data/raw/bank-marketing'
OUT = ROOT / 'analysis/results/v2/bank-marketing-audit'
ARCHIVE_HASH = 'e0bf5f5de5b846e2f18e9d90606637267d46dfa260e0f17bb12e605db5efbeb4'
EDITIONS = {
    'bank-full.csv': (45211, 17, -1),
    'bank-additional-full.csv': (41188, 21, 999),
    'bank.csv': (4521, 17, -1),
    'bank-additional.csv': (4119, 21, 999),
}
MONTHS = 'jan feb mar apr may jun jul aug sep oct nov dec'.split()
# Conservative research inputs: availability before contact must still be checked in real deployments.
HISTORY = ['pdays', 'previous', 'poutcome']
PROFILE = ['age', 'job', 'marital', 'education', 'default', 'housing', 'loan']


def load_sources():
    archive = (RAW / 'source.zip').read_bytes()
    if sha256(archive).hexdigest() != ARCHIVE_HASH:
        raise ValueError('Bank Marketing archive fingerprint changed')
    manifest = {
        'publisher': 'UCI Machine Learning Repository',
        'dataset_doi': '10.24432/C5K306',
        'publisher_url': 'https://archive.ics.uci.edu/dataset/222/bank+marketing',
        'publisher_license': 'CC BY 4.0',
        'archive_sha256': ARCHIVE_HASH,
        'members': [],
    }
    frames = {}
    with ZipFile(BytesIO(archive)) as outer:
        if outer.testzip() is not None:
            raise ValueError('Invalid outer ZIP')
        for archive_name in ('bank.zip', 'bank-additional.zip'):
            payload = outer.read(archive_name)
            with ZipFile(BytesIO(payload)) as inner:
                if inner.testzip() is not None:
                    raise ValueError(f'Invalid nested ZIP {archive_name}')
                for member in inner.namelist():
                    name = Path(member).name
                    if name not in EDITIONS and not name.endswith('-names.txt'):
                        continue
                    content = inner.read(member)
                    entry = {'archive': archive_name, 'nested_archive_sha256': sha256(payload).hexdigest(),
                             'member': member, 'bytes': len(content), 'sha256': sha256(content).hexdigest()}
                    if name in EDITIONS:
                        frame = pd.read_csv(BytesIO(content), sep=';')
                        expected_rows, expected_cols, _ = EDITIONS[name]
                        if frame.shape != (expected_rows, expected_cols):
                            raise ValueError(f'Unexpected shape for {name}: {frame.shape}')
                        if set(frame.y.unique()) != {'yes', 'no'}:
                            raise ValueError(f'Invalid outcome labels in {name}')
                        if name.endswith('-full.csv'):
                            if (RAW / name).read_bytes() != content:
                                raise ValueError(f'Extracted file mismatch: {name}')
                            entry['local_extracted_match'] = True
                        frames[name] = frame
                    manifest['members'].append(entry)
    if set(frames) != set(EDITIONS):
        raise ValueError('Missing source editions')
    return frames, manifest


def profile(name, df):
    rows = len(df)
    _, _, sentinel = EDITIONS[name]
    y = df.y.eq('yes')
    unknown = df.eq('unknown')
    features = df.drop(columns='y')
    summary = {
        'edition': name, 'rows': rows, 'columns': len(df.columns),
        'null_cells': int(df.isna().sum().sum()), 'unknown_cells': int(unknown.sum().sum()),
        'rows_with_unknown': int(unknown.any(axis=1).sum()),
        'exact_duplicate_rows_after_first': int(df.duplicated().sum()),
        'duplicate_feature_rows_after_first': int(features.duplicated().sum()),
        'positive': int(y.sum()), 'negative': int((~y).sum()), 'positive_pct': round(100*y.mean(), 4),
        'never_contacted_sentinel': sentinel, 'sentinel_rows': int(df.pdays.eq(sentinel).sum()),
        'sentinel_with_previous_contacts': int((df.pdays.eq(sentinel) & df.previous.gt(0)).sum()),
        'non_sentinel_with_zero_previous': int((df.pdays.ne(sentinel) & df.previous.eq(0)).sum()),
        'duration_zero': int(df.duration.eq(0).sum()),
        'duration_zero_positive': int((df.duration.eq(0) & y).sum()),
        'invalid_nonnegative_counts': int((df[['duration', 'previous']] < 0).any(axis=1).sum()),
        'campaign_less_than_one': int(df.campaign.lt(1).sum()),
        'unexpected_negative_pdays': int((df.pdays.lt(0) & df.pdays.ne(sentinel)).sum()),
        'age_under_18': int((df.age < 18).sum()),
        'invalid_month': int((~df.month.isin(MONTHS)).sum()),
        'invalid_day': int((~df.day.between(1,31)).sum()) if 'day' in df else int((~df.day_of_week.isin(['mon','tue','wed','thu','fri'])).sum()),
    }
    # Feature-equivalent records may be different people; contradictions are evidence against using features as identifiers.
    df_outcomes = df.groupby(list(features.columns), dropna=False).y.nunique()
    summary['feature_groups_with_conflicting_outcome'] = int(df_outcomes.gt(1).sum())
    columns = []
    distributions = []
    for field in df:
        s = df[field]
        numeric = pd.api.types.is_numeric_dtype(s)
        columns.append({'edition': name, 'field': field, 'dtype': str(s.dtype), 'null_count': int(s.isna().sum()),
                        'unknown_count': int(s.eq('unknown').sum()), 'distinct': int(s.nunique()),
                        'minimum': s.min() if numeric else None, 'median': s.median() if numeric else None,
                        'maximum': s.max() if numeric else None})
        if not numeric:
            for category, count in s.value_counts(dropna=False).items():
                distributions.append({'edition': name, 'field': field, 'category': str(category), 'count': int(count)})
    return summary, columns, distributions


def overlap(full, sample):
    full_counts = Counter(map(tuple, full.itertuples(index=False, name=None)))
    sample_counts = Counter(map(tuple, sample.itertuples(index=False, name=None)))
    return sum(min(count, full_counts[row]) for row, count in sample_counts.items())


def chronological_checks(name, df):
    # Publisher order is chronological. No complete timestamps exist in either file.
    n = len(df)
    boundaries = [0, int(n*.6), int(n*.8), n]
    features = df.drop(columns=['y', 'duration'])
    # A fixture-free, prospective baseline also excludes realized contact and current campaign count.
    inputs = [field for field in PROFILE + ['balance'] + HISTORY if field in df.columns]
    rows = []
    for part, start, stop in zip(['train', 'validation', 'test'], boundaries, boundaries[1:]):
        block = df.iloc[start:stop]
        positive = int(block.y.eq('yes').sum())
        rows.append({'edition': name, 'partition': part, 'start_row_zero_based': start, 'end_row_exclusive': stop,
                     'rows': len(block), 'positive': positive, 'positive_pct': round(100*positive/len(block),4),
                     'first_month': block.month.iloc[0], 'last_month': block.month.iloc[-1]})
    overlaps = []
    for label, fields in [('exact_record', list(df.columns)), ('all_features_except_duration', list(features.columns)), ('conservative_profile_history', inputs)]:
        seen = set()
        for part, start, stop in zip(['train', 'validation', 'test'], boundaries, boundaries[1:]):
            signatures = list(map(tuple, df.iloc[start:stop][fields].itertuples(index=False, name=None)))
            overlaps.append({'edition': name, 'signature': label, 'partition': part,
                             'rows_matching_earlier_partition': sum(row in seen for row in signatures)})
            seen.update(signatures)
    monthly = df.groupby('month', sort=False).y.agg(rows='size', positive=lambda s: s.eq('yes').sum()).reset_index()
    monthly.insert(0, 'edition', name)
    monthly['positive_pct'] = 100*monthly.positive/monthly.rows
    return rows, overlaps, monthly


def main():
    frames, manifest = load_sources()
    OUT.mkdir(parents=True, exist_ok=True)
    summaries, columns, categories, splits, overlaps, months = [], [], [], [], [], []
    for name, df in frames.items():
        summary, profile_rows, distribution = profile(name, df)
        summaries.append(summary)
        columns.extend(profile_rows)
        categories.extend(distribution)
        if name.endswith('-full.csv'):
            split, shared, monthly = chronological_checks(name, df)
            splits.extend(split)
            overlaps.extend(shared)
            months.append(monthly)
    sample_overlap = [{'full': full, 'sample': sample, 'sample_rows': len(frames[sample]),
                       'matching_rows_with_multiplicity': overlap(frames[full], frames[sample])}
                      for full, sample in [('bank-full.csv','bank.csv'), ('bank-additional-full.csv','bank-additional.csv')]]
    for filename, rows in [('edition_quality.csv', summaries), ('column_quality.csv', columns),
                           ('category_counts.csv', categories), ('chronological_partitions.csv', splits),
                           ('partition_feature_overlap.csv', overlaps), ('sample_overlap.csv', sample_overlap)]:
        pd.DataFrame(rows).to_csv(OUT / filename, index=False)
    pd.concat(months).to_csv(OUT / 'month_of_year_response.csv', index=False, float_format='%.4f')
    (OUT / 'provenance_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
    print(pd.DataFrame(summaries).to_string(index=False))
    print(pd.DataFrame(splits).to_string(index=False))
    print(pd.DataFrame(overlaps).to_string(index=False))
    print(pd.DataFrame(sample_overlap).to_string(index=False))


if __name__ == '__main__':
    main()
