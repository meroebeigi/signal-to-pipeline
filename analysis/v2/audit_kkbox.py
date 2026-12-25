"""Local, bounded-memory audit of authorized KKBox competition files.

Run after extract_kkbox.py. Requires DuckDB (pip install duckdb).
Detailed aggregate reports and database scratch files remain in data/raw/kkbox.
"""
import argparse
import csv
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
if (ROOT / '.deps').is_dir():
    sys.path.insert(0, str(ROOT / '.deps'))
import duckdb

RAW = ROOT / 'data/raw/kkbox'
CSV_DIR = RAW / 'csv'
REPORT_DIR = RAW / 'audit'
LABEL = {'msno': 'VARCHAR', 'is_churn': 'BIGINT'}
TEMPLATE = {'msno': 'VARCHAR', 'is_churn': 'DOUBLE'}
MEMBER = {'msno': 'VARCHAR', 'city': 'BIGINT', 'bd': 'BIGINT', 'gender': 'VARCHAR',
          'registered_via': 'BIGINT', 'registration_init_time': 'VARCHAR'}
TRANSACTION = {'msno': 'VARCHAR', 'payment_method_id': 'BIGINT', 'payment_plan_days': 'BIGINT',
               'plan_list_price': 'BIGINT', 'actual_amount_paid': 'BIGINT', 'is_auto_renew': 'BIGINT',
               'transaction_date': 'VARCHAR', 'membership_expire_date': 'VARCHAR', 'is_cancel': 'BIGINT'}
LOG = {'msno': 'VARCHAR', 'date': 'VARCHAR', 'num_25': 'BIGINT', 'num_50': 'BIGINT', 'num_75': 'BIGINT',
       'num_985': 'BIGINT', 'num_100': 'BIGINT', 'num_unq': 'BIGINT', 'total_secs': 'DOUBLE'}
SCHEMAS = {'train': LABEL, 'train_v2': LABEL, 'sample_submission_zero': TEMPLATE, 'sample_submission_v2': TEMPLATE,
           'members_v3': MEMBER, 'transactions': TRANSACTION, 'transactions_v2': TRANSACTION,
           'user_logs_v2': LOG, 'user_logs': LOG}
DATES = {'registration_init_time', 'transaction_date', 'membership_expire_date', 'date'}


def ident(name):
    return '"' + name.replace('"', '""') + '"'


def query(con, statement, params=None):
    cursor = con.execute(statement, params or [])
    return dict(zip((field[0] for field in cursor.description), cursor.fetchone()))


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, default=str)+'\n', encoding='utf-8')


def count_where(con, table, conditions):
    clauses = [f'count(*) FILTER (WHERE {condition}) AS {ident(name)}' for name, condition in conditions.items()]
    return query(con, f'SELECT {", ".join(clauses)} FROM {ident(table)}')


def wait_for_verified_file(table, seconds=3600):
    expires = time.monotonic() + seconds
    while time.monotonic() < expires:
        manifest_path = RAW / 'provenance_manifest.json'
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            except json.JSONDecodeError:
                time.sleep(2)
                continue
            for entry in manifest['members']:
                if entry.get('csv') == table + '.csv' and entry.get('nested_extraction_success'):
                    path = CSV_DIR / entry['csv']
                    if path.is_file() and path.stat().st_size == entry['csv_bytes']:
                        return path
        time.sleep(2)
    raise TimeoutError(f'No verified extracted CSV available for {table}')


def load_table(con, table, schema, path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        header = next(csv.reader(handle))
    if set(header) != set(schema) or len(header) != len(schema):
        raise ValueError(f'Unexpected schema for {table}: {header}')
    columns = '{' + ', '.join(f"'{name}':'{schema[name]}'" for name in header) + '}'
    con.execute(f'CREATE OR REPLACE TABLE {ident(table)} AS SELECT * FROM read_csv(?, columns={columns}, '
                "header=true, auto_detect=false, delim=',', strict_mode=true, ignore_errors=false)", [str(path)])


def literal(value):
    return "'" + (value.as_posix() if isinstance(value, Path) else str(value)).replace("'", "''") + "'"


def partition_large_log(con, path):
    # Partition by calendar month once, so duplicate checks never group all daily keys at the same time.
    output = RAW / 'log_partitions'
    marker = RAW / 'log_partitions_complete.json'
    with path.open(encoding='utf-8-sig', newline='') as handle:
        header = next(csv.reader(handle))
    if set(header) != set(LOG) or len(header) != len(LOG):
        raise ValueError('Unexpected original listening-log schema')
    if not marker.exists():
        if output.exists():
            raise ValueError('Incomplete prior partition directory; preserve it and select a fresh scratch directory')
        columns = '{' + ', '.join(f"'{name}':'{LOG[name]}'" for name in header) + '}'
        bucket = "CASE WHEN regexp_full_match(date, '[0-9]{8}') THEN left(date,6) ELSE 'invalid' END"
        con.execute(f"COPY (SELECT *, {bucket} AS month_bucket FROM read_csv({literal(path)}, columns={columns}, "
                    "header=true, auto_detect=false, delim=',', strict_mode=true, ignore_errors=false)) TO "
                    f"{literal(output)} (FORMAT PARQUET, PARTITION_BY (month_bucket), COMPRESSION ZSTD)")
        save_json(marker, {'source': path.name, 'source_bytes': path.stat().st_size})
    elif json.loads(marker.read_text(encoding='utf-8'))['source_bytes'] != path.stat().st_size:
        raise ValueError('Partitioned log archive does not match extracted file size')
    fields = ', '.join(map(ident, LOG))
    con.execute(f"CREATE OR REPLACE VIEW user_logs AS SELECT {fields} FROM "
                f"read_parquet({literal(output / '*' / '*.parquet')}, hive_partitioning=false)")
    return output


def partitioned_log_duplicates(con, folder):
    fields = ', '.join(map(ident, LOG))
    totals = {'repeated_key_groups': 0, 'repeated_key_rows_after_first': 0,
              'rows_in_repeated_key_groups': 0, 'exact_repeated_rows_after_first': 0}
    details = []
    for bucket in sorted(folder.glob('month_bucket=*')):
        if not bucket.is_dir():
            continue
        con.execute(f"CREATE OR REPLACE VIEW log_month AS SELECT {fields} FROM "
                    f"read_parquet({literal(bucket / '*.parquet')}, hive_partitioning=false)")
        result = duplicates(con, 'log_month', LOG)
        details.append({'month_bucket': bucket.name.split('=',1)[1], **query(con,'SELECT count(*) AS rows FROM log_month'), **result})
        for field in totals:
            totals[field] += result[field]
        print('Checked listening-log partition', bucket.name, flush=True)
    totals['candidate_key'] = 'msno + date'
    save_json(REPORT_DIR / 'log_partition_quality.json', details)
    return totals


def profile(con, table, schema):
    expressions = ['count(*) AS rows', 'count(*) FILTER (WHERE msno IS NULL OR trim(msno)=\'\') AS missing_id_rows']
    for field, dtype in schema.items():
        name = ident(field)
        expressions.append(f'count(*) FILTER (WHERE {name} IS NULL) AS {ident(field+"_nulls")}')
        if field in DATES:
            parsed = f"try_strptime({name}, '%Y%m%d')::DATE"
            expressions.extend([f'min({parsed}) AS {ident(field+"_min")}', f'max({parsed}) AS {ident(field+"_max")}',
                                f'count(*) FILTER (WHERE {name} IS NOT NULL AND ({parsed}) IS NULL) AS {ident(field+"_invalid")}'])
        elif dtype != 'VARCHAR':
            expressions.extend([f'min({name}) AS {ident(field+"_min")}', f'max({name}) AS {ident(field+"_max")}',
                                f'count(*) FILTER (WHERE {name}<0) AS {ident(field+"_negative")}'])
    return query(con, f'SELECT {", ".join(expressions)} FROM {ident(table)}')


def duplicates(con, table, schema):
    table_id = ident(table)
    if schema == LOG:
        # Subscriber/day is the candidate key. External grouping can spill to local disk.
        keys = ['msno', 'date']
    elif schema == TRANSACTION:
        keys = ['msno', 'transaction_date']
    else:
        keys = ['msno']
    key_list = ', '.join(map(ident, keys))
    con.execute(f'CREATE OR REPLACE TABLE duplicate_keys AS SELECT {key_list}, count(*) AS n FROM {table_id} '
                f'GROUP BY {key_list} HAVING count(*) > 1')
    result = query(con, 'SELECT count(*) AS repeated_key_groups, coalesce(sum(n - 1),0) AS repeated_key_rows_after_first, '
                   'coalesce(sum(n),0) AS rows_in_repeated_key_groups FROM duplicate_keys')
    if result['repeated_key_groups']:
        key_match = ' AND '.join(f't.{ident(key)} IS NOT DISTINCT FROM d.{ident(key)}' for key in keys)
        columns = ', '.join(f't.{ident(field)}' for field in schema)
        result.update(query(con, 'SELECT coalesce(sum(n-1),0) AS exact_repeated_rows_after_first FROM '
                            f'(SELECT count(*) AS n FROM {table_id} t JOIN duplicate_keys d ON {key_match} GROUP BY {columns} HAVING count(*)>1)'))
    else:
        result['exact_repeated_rows_after_first'] = 0
    if schema == LABEL:
        result.update(query(con, f'SELECT count(*) AS conflicting_label_groups FROM (SELECT msno FROM {table_id} '
                            'GROUP BY msno HAVING count(DISTINCT is_churn)>1)'))
    con.execute('DROP TABLE duplicate_keys')
    result['candidate_key'] = ' + '.join(keys)
    return result


def domain_checks(con, table, schema):
    if schema == LABEL:
        return count_where(con, table, {'churn_positive': 'is_churn=1', 'churn_negative': 'is_churn=0',
                                        'invalid_target': 'is_churn IS NULL OR is_churn NOT IN (0,1)'})
    if schema == TEMPLATE:
        return count_where(con, table, {'zero_placeholders': 'is_churn=0', 'nonzero_placeholders': 'is_churn<>0'})
    if schema == MEMBER:
        return count_where(con, table, {'age_zero': 'bd=0', 'age_outside_1_to_110': 'bd NOT BETWEEN 1 AND 110',
                                        'unknown_gender': "gender IS NULL OR gender NOT IN ('male','female')"})
    if schema == TRANSACTION:
        return count_where(con, table, {'invalid_auto_renew': 'is_auto_renew IS NULL OR is_auto_renew NOT IN (0,1)',
                                        'invalid_cancel': 'is_cancel IS NULL OR is_cancel NOT IN (0,1)',
                                        'zero_plan_days': 'payment_plan_days=0', 'zero_paid': 'actual_amount_paid=0',
                                        'cancelled': 'is_cancel=1', 'expiry_before_transaction':
                                        "try_strptime(membership_expire_date,'%Y%m%d') < try_strptime(transaction_date,'%Y%m%d')"})
    return count_where(con, table, {'negative_listening_rows': 'total_secs<0 OR num_25<0 OR num_50<0 OR num_75<0 OR num_985<0 OR num_100<0 OR num_unq<0',
                                    'zero_seconds_positive_counts': 'total_secs=0 AND (num_25+num_50+num_75+num_985+num_100)>0',
                                    'daily_seconds_over_86400': 'total_secs>86400',
                                    'nonfinite_total_seconds': 'total_secs IS NOT NULL AND NOT isfinite(total_secs)',
                                    'unique_songs_above_play_count': 'num_unq > (num_25+num_50+num_75+num_985+num_100)'})


def build_ids(con, table, schema):
    date = 'transaction_date' if schema == TRANSACTION else 'date' if schema == LOG else 'registration_init_time' if schema == MEMBER else None
    date_collapse = f",min(try_strptime({ident(date)},'%Y%m%d')::DATE) AS earliest_date" if date else ''
    con.execute(f'CREATE OR REPLACE TABLE {ident(table+"_ids")} AS SELECT msno{date_collapse} FROM {ident(table)} '
                "WHERE msno IS NOT NULL AND trim(msno)<>'' GROUP BY msno")
    return query(con, f'SELECT count(*) AS distinct_nonempty_ids FROM {ident(table+"_ids")}')


def build_partitioned_log_ids(con, folder, summary):
    # Collapse each month first to avoid a single global hash aggregation over 392M rows.
    con.execute('CREATE OR REPLACE TABLE log_month_ids(msno VARCHAR, earliest_date_raw VARCHAR)')
    for bucket in sorted(folder.glob('month_bucket=*')):
        if not bucket.is_dir():
            continue
        source = f"read_parquet({literal(bucket / '*.parquet')}, hive_partitioning=false)"
        date_expr = 'min(date)' if summary['date_invalid'] == 0 else "min(CASE WHEN try_strptime(date,'%Y%m%d') IS NOT NULL THEN date END)"
        con.execute(f"INSERT INTO log_month_ids SELECT msno, {date_expr} FROM {source} "
                    "WHERE msno IS NOT NULL AND trim(msno)<>'' GROUP BY msno")
        print('Collapsed subscriber history', bucket.name, flush=True)
    con.execute("CREATE OR REPLACE TABLE user_logs_ids AS SELECT msno, "
                "try_strptime(min(earliest_date_raw),'%Y%m%d')::DATE AS earliest_date "
                "FROM log_month_ids GROUP BY msno")
    con.execute('DROP TABLE log_month_ids')
    return query(con, 'SELECT count(*) AS distinct_nonempty_ids FROM user_logs_ids')


def prior_log_checks(summary_path, partition_path):
    summary = json.loads(summary_path.read_text(encoding='utf-8'))
    details = json.loads(partition_path.read_text(encoding='utf-8'))
    if sum(row['rows'] for row in details) != summary['rows']:
        raise ValueError('Saved monthly counts do not reconcile to full log profile')
    for field in ('repeated_key_groups','repeated_key_rows_after_first','rows_in_repeated_key_groups','exact_repeated_rows_after_first'):
        summary[field] = sum(row[field] for row in details)
    summary['candidate_key'] = 'msno + date'
    return summary


def coverage(con):
    member_columns = {row[1] for row in con.execute("PRAGMA table_info('members_v3_ids')").fetchall()}
    if 'earliest_date' not in member_columns:
        load_table(con, 'members_v3', MEMBER, CSV_DIR / 'members_v3.csv')
        build_ids(con, 'members_v3', MEMBER)
        con.execute('DROP TABLE members_v3')
    result = []
    cohort_cutoff = {'train': '2017-01-31', 'train_v2': '2017-02-28',
                     'sample_submission_zero': '2017-02-28', 'sample_submission_v2': '2017-03-31'}
    for cohort, cutoff in cohort_cutoff.items():
        for source in ('members_v3', 'transactions', 'transactions_v2', 'user_logs', 'user_logs_v2'):
            source_date = ", count(s.msno) FILTER (WHERE s.earliest_date <= CAST(? AS DATE)) AS matched_at_or_before_cutoff"
            parameters = [cutoff]
            result.append({'cohort': cohort, 'source': source, 'cutoff': cutoff, **query(con,
                           f'SELECT count(*) AS cohort_ids, count(s.msno) AS matched_any_time{source_date} '
                           f'FROM {ident(cohort+"_ids")} c LEFT JOIN {ident(source+"_ids")} s USING(msno)', parameters)})
    overlaps = []
    for left, right in [('train', 'train_v2'), ('train','sample_submission_zero'), ('train_v2','sample_submission_zero'),
                        ('train_v2','sample_submission_v2'), ('sample_submission_zero','sample_submission_v2'),
                        ('transactions','transactions_v2'), ('user_logs','user_logs_v2')]:
        overlaps.append({'left': left, 'right': right, **query(con, f'SELECT count(*) AS shared_subscribers '
                         f'FROM {ident(left+"_ids")} l JOIN {ident(right+"_ids")} r USING(msno)')})
    return {'coverage': result, 'subscriber_overlap': overlaps}


def supplementary_checks(con):
    load_table(con, 'transactions', TRANSACTION, CSV_DIR / 'transactions.csv')
    load_table(con, 'transactions_v2', TRANSACTION, CSV_DIR / 'transactions_v2.csv')
    base_cutoff = '20170228'
    overlap = query(con, "SELECT count(*) FILTER (WHERE transaction_date <= ?) AS earlier_v2_rows, "
                    "count(*) FILTER (WHERE transaction_date > ?) AS later_v2_rows FROM transactions_v2",
                    [base_cutoff, base_cutoff])
    equality = ' AND '.join(f'b.{ident(name)} IS NOT DISTINCT FROM v.{ident(name)}' for name in TRANSACTION)
    overlap.update(query(con, "SELECT count(*) AS earlier_v2_rows_matching_base_record FROM transactions_v2 v "
                         "WHERE v.transaction_date <= ? AND EXISTS (SELECT 1 FROM transactions b WHERE " + equality + ')', [base_cutoff]))
    for table in ('transactions', 'transactions_v2'):
        overlap[table+'_expiry_flags'] = count_where(con, table, {'epoch_expiry': "membership_expire_date='19700101'",
            'noncancel_expiry_before_transaction': "is_cancel=0 AND try_strptime(membership_expire_date,'%Y%m%d') < try_strptime(transaction_date,'%Y%m%d')"})
        con.execute(f'DROP TABLE {ident(table)}')
    load_table(con, 'user_logs_v2', LOG, CSV_DIR / 'user_logs_v2.csv')
    overlap['user_logs_v2_additional_quality'] = domain_checks(con,'user_logs_v2',LOG)
    con.execute('DROP TABLE user_logs_v2')
    return overlap


def cohort_candidate_diagnostics():
    """Test candidate overlap under the sponsor's example one-month history rule.

    This is a cohort-mapping diagnostic, not regenerated labels or a claim that the
    example script is an exact description of every published cohort.
    """
    con = duckdb.connect()
    con.execute("SET memory_limit='5GB'")
    con.execute("SET threads=4")
    con.execute('SET temp_directory=?', [str(RAW/'candidate_temp')])
    con.execute('SET preserve_insertion_order=false')
    for table in ('train','train_v2','sample_submission_zero','sample_submission_v2'):
        load_table(con, table, SCHEMAS[table], CSV_DIR/(table+'.csv'))
    for table in ('transactions','transactions_v2'):
        load_table(con, table, TRANSACTION, CSV_DIR/(table+'.csv'))
    con.execute("CREATE TEMP TABLE candidate_history AS SELECT * FROM transactions WHERE transaction_date >= '20170101' "
                "UNION ALL SELECT * FROM transactions_v2 WHERE transaction_date > '20170228'")
    results = []
    for start, cutoff, expires_start, expires_end in [('20170101','20170131','20170201','20170228'),
                                                     ('20170201','20170228','20170301','20170331'),
                                                     ('20170301','20170331','20170401','20170430')]:
        con.execute("CREATE OR REPLACE TEMP TABLE candidates AS SELECT msno FROM (SELECT msno, membership_expire_date, "
                    "row_number() OVER (PARTITION BY msno ORDER BY transaction_date DESC, "
                    "concat(plan_list_price,payment_plan_days,payment_method_id) ASC, is_cancel DESC, "
                    "CASE WHEN is_cancel=1 THEN try_cast(membership_expire_date AS BIGINT) "
                    "ELSE -try_cast(membership_expire_date AS BIGINT) END ASC) AS rank "
                    "FROM candidate_history WHERE transaction_date BETWEEN ? AND ?) "
                    "WHERE rank=1 AND membership_expire_date BETWEEN ? AND ?", [start,cutoff,expires_start,expires_end])
        n = query(con,'SELECT count(*) AS candidate_count FROM candidates')['candidate_count']
        for cohort in ('train','train_v2','sample_submission_zero','sample_submission_v2'):
            matched = query(con, f'SELECT count(*) AS matched_rows FROM {ident(cohort)} c JOIN candidates k USING(msno)')
            results.append({'history_start':start,'history_cutoff':cutoff,'expiry_start':expires_start,'expiry_end':expires_end,
                            'candidate_count':n,'cohort':cohort,**matched})
    save_json(REPORT_DIR/'candidate_diagnostics.json', results)
    con.close()
    print('Completed candidate-cohort diagnostic', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tables', nargs='+', choices=SCHEMAS, default=list(SCHEMAS))
    parser.add_argument('--memory-limit', default='6GB')
    parser.add_argument('--threads', type=int, default=6)
    parser.add_argument('--candidate-diagnostics-only', action='store_true')
    args = parser.parse_args()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if args.candidate_diagnostics_only:
        cohort_candidate_diagnostics()
        return
    con = duckdb.connect(str(RAW / 'audit.duckdb'))
    con.execute('SET memory_limit = ?', [args.memory_limit])
    con.execute('SET threads = ?', [args.threads])
    con.execute('SET temp_directory = ?', [str(RAW / 'duckdb_temp')])
    con.execute('SET preserve_insertion_order = false')
    for table in args.tables:
        schema = SCHEMAS[table]
        if (REPORT_DIR / (table+'.json')).exists():
            print('Previously completed', table, flush=True)
            continue
        path = wait_for_verified_file(table)
        print('Loading', table, flush=True)
        partitions = partition_large_log(con, path) if table == 'user_logs' else None
        if partitions is None:
            load_table(con, table, schema, path)
        profile_path = REPORT_DIR / (table+'.profile.json')
        partition_path = REPORT_DIR / 'log_partition_quality.json'
        if partitions and profile_path.exists() and partition_path.exists():
            summary = prior_log_checks(profile_path, partition_path)
            print('Resuming verified full profile and monthly duplicate diagnostics', flush=True)
        else:
            print('Profiling', table, flush=True)
            summary = profile(con, table, schema)
            summary.update(domain_checks(con, table, schema))
            save_json(profile_path, summary)
            print('Checking duplicates and subscriber keys', table, flush=True)
            summary.update(partitioned_log_duplicates(con, partitions) if partitions else duplicates(con, table, schema))
        summary.update(build_partitioned_log_ids(con, partitions, summary) if partitions else build_ids(con, table, schema))
        save_json(REPORT_DIR / (table+'.json'), summary)
        con.execute(f'DROP {"VIEW" if partitions else "TABLE"} {ident(table)}')
        con.execute('CHECKPOINT')
        print('Completed', table, 'rows', summary['rows'], flush=True)
    if all((REPORT_DIR/(table+'.json')).exists() for table in SCHEMAS):
        save_json(REPORT_DIR/'relationships.json', coverage(con))
        save_json(REPORT_DIR/'edition_overlap.json', supplementary_checks(con))
        print('Completed relationship and edition coverage', flush=True)
    con.close()
    if all((REPORT_DIR/(table+'.json')).exists() for table in SCHEMAS) and not (REPORT_DIR/'candidate_diagnostics.json').exists():
        cohort_candidate_diagnostics()


if __name__ == '__main__':
    main()
