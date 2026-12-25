"""Extract the authorized official KKBox ZIP locally and record archive fingerprints.

Usage: python analysis/v2/extract_kkbox.py PATH_TO_OFFICIAL_ZIP
Requires libarchive tar with 7z support. No restricted rows leave data/raw/kkbox.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2] / 'data/raw/kkbox'
EXPECTED = {'WSDMChurnLabeller.scala', 'members_v3.csv.7z', 'sample_submission_v2.csv.7z',
            'sample_submission_zero.csv.7z', 'train.csv.7z', 'train_v2.csv.7z', 'transactions.csv.7z',
            'transactions_v2.csv.7z', 'user_logs.csv.7z', 'user_logs_v2.csv.7z'}


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def extract(source):
    archives = ROOT / 'archives'
    csv_dir = ROOT / 'csv'
    archives.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(exist_ok=True)
    manifest = {'source_archive_name': source.name, 'source_archive_bytes': source.stat().st_size,
                'source_archive_sha256': digest(source), 'members': []}
    with zipfile.ZipFile(source) as bundle:
        if set(bundle.namelist()) != EXPECTED or len(bundle.namelist()) != len(EXPECTED):
            raise ValueError('Unexpected competition ZIP members')
        for name in sorted(EXPECTED, key=lambda member: bundle.getinfo(member).file_size):
            dest = archives / name
            with bundle.open(name) as original, dest.open('wb') as output:
                shutil.copyfileobj(original, output, 8 * 1024 * 1024)
            if dest.stat().st_size != bundle.getinfo(name).file_size:
                raise ValueError(f'Incomplete outer member {name}')
            entry = {'archive_member': name, 'bytes': dest.stat().st_size, 'sha256': digest(dest),
                     'zip_crc_verified': True}
            if name.endswith('.7z'):
                listing = subprocess.check_output(['tar', '-tf', str(dest)], text=True).splitlines()
                entries = [member for member in listing if not member.endswith('/')]
                if len(entries) != 1 or PurePosixPath(entries[0]).name != name[:-3]:
                    raise ValueError(f'Unexpected nested file in {name}')
                output = csv_dir / name[:-3]
                with output.open('wb') as handle:
                    subprocess.run(['tar', '-xOf', str(dest), entries[0]], stdout=handle, check=True)
                entry.update({'csv': output.name, 'csv_bytes': output.stat().st_size,
                              'csv_sha256': digest(output), 'nested_extraction_success': True})
            manifest['members'].append(entry)
            (ROOT / 'provenance_manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')
            print('Verified and extracted', name, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source_zip', type=Path)
    extract(parser.parse_args().source_zip)
