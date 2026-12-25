"""Fail-closed source and model eligibility boundary for Signal to Pipeline 2.0.

Use python -m analysis.v2.eligibility --help from the repository root.
Historical audit scripts are read-only evidence tools; new training uses this API.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys

ROOT = Path(__file__).resolve().parents[2]
AUDITED_STATUSES = {
    'audited_independent_research_benchmark',
    'audited_restricted_noncommercial_benchmark',
    'audited_restricted_research_benchmark',
    'approved_authorized_operational_data',
}


class EligibilityError(ValueError):
    """An operation is prohibited or its provenance cannot be verified."""


def reject_legacy_pipeline(name):
    raise EligibilityError(
        f'Legacy 1.x pipeline disabled: {name}. Its source or model is ineligible for 2.0. '
        'Historical reports remain readable. Use python -m analysis.v2.eligibility status.'
    )


def read_registry(path, key):
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
        records = data[key]
        if data['policy_version'] != '2.0' or not isinstance(records, list):
            raise ValueError('unsupported registry version or format')
        ids = [record['id'] for record in records]
        if any(not isinstance(value, str) or not value for value in ids) or len(set(ids)) != len(ids):
            raise ValueError('missing or duplicate registry IDs')
        return data, dict(zip(ids, records))
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise EligibilityError(f'Cannot verify registry {path.name}: {error}') from error


def safe_path(base, relative, required_prefix=None):
    """Bind registry paths to the intended store and reject symlink escapes."""
    if not isinstance(relative, str) or '\\' in relative or ':' in relative:
        raise EligibilityError('Registry path must be a relative POSIX-style path')
    path = PurePosixPath(relative)
    if path.is_absolute() or '..' in path.parts or not path.parts:
        raise EligibilityError(f'Unsafe registry path: {relative}')
    if required_prefix and path.parts[:len(required_prefix)] != required_prefix:
        raise EligibilityError(f'Path outside approved store: {relative}')
    try:
        resolved = (base / Path(*path.parts)).resolve(strict=True)
        resolved.relative_to(base.resolve() / Path(*(required_prefix or ())))
    except (OSError, ValueError) as error:
        raise EligibilityError(f'Approved path unavailable or outside its store: {relative}') from error
    if not resolved.is_file():
        raise EligibilityError(f'Approved path is not a file: {relative}')
    return resolved


@contextmanager
def verified_file(base, record, required_prefix):
    """Hash the exact open handle before exposing its bytes to a consumer."""
    try:
        path = safe_path(base, record['path'], required_prefix)
        expected = record['sha256']
        if not isinstance(expected, str) or len(expected) != 64:
            raise EligibilityError('Missing valid expected SHA-256')
        with path.open('rb') as stream:
            before = os.fstat(stream.fileno())
            if 'bytes' in record and before.st_size != record['bytes']:
                raise EligibilityError(f'File size differs from audited evidence: {record["path"]}')
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            if digest != expected:
                raise EligibilityError(f'SHA-256 differs from audited evidence: {record["path"]}')
            stream.seek(0)
            yield stream
            after = os.fstat(stream.fileno())
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise EligibilityError(f'File changed during verified read: {record["path"]}')
    except (KeyError, OSError, TypeError) as error:
        raise EligibilityError(f'Cannot verify required file: {error}') from error


@dataclass(frozen=True)
class TrainingBatch:
    """Verified historical source observations projected onto one reviewed contract."""
    X: object
    y: object
    source_id: str
    contract_id: str
    mode: str
    input_sha256: str
    split_policy: str
    categorical_features: tuple[str, ...]
    constraints: str

    def summary(self):
        return {'source_id': self.source_id, 'contract_id': self.contract_id, 'mode': self.mode,
                'rows': len(self.X), 'features': list(self.X.columns), 'target': self.y.name,
                'target_counts': {str(key): int(value) for key, value in self.y.value_counts().items()},
                'input_sha256': self.input_sha256, 'split_policy': self.split_policy,
                'constraints': self.constraints}


class EligibilityGuard:
    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()
        self.policy, self.sources = read_registry(self.root / 'data/dataset-registry-v2.json', 'sources')
        if (self.policy.get('default') != 'deny_unregistered_or_ineligible_sources'
                or self.policy.get('synthetic_data_allowed') is not False
                or self.policy.get('operational_training_requires_authorized_real_business_data') is not True):
            raise EligibilityError('Source registry does not enforce the required default-deny real-data policy')

    def authorize_source(self, source_id, mode='benchmark'):
        source = self.sources.get(source_id)
        if source is None:
            raise EligibilityError(f'Unregistered source: {source_id}')
        if source.get('status') not in AUDITED_STATUSES:
            raise EligibilityError(f'Source {source_id} denied: {source.get("status", "unverified")}')
        modes = source.get('allowed_modes')
        if not isinstance(modes, list) or mode not in {'benchmark', 'operational'} or mode not in modes:
            raise EligibilityError(f'Source {source_id} is not approved for {mode} mode')
        if mode == 'operational' and (source.get('operational') is not True
                                     or source.get('status') != 'approved_authorized_operational_data'):
            raise EligibilityError('Operational mode requires independently approved authorized business data')
        if not source.get('audit_document'):
            raise EligibilityError(f'Source {source_id} lacks audit evidence')
        audit = source['audit_document']
        if not isinstance(audit, str) or not audit.startswith('../docs/'):
            raise EligibilityError('Source audit document must resolve under project docs')
        safe_path(self.root, audit[3:], ('docs',))
        return source

    def file_record(self, source_id, file_id, mode='benchmark'):
        source = self.authorize_source(source_id, mode)
        record = source.get('audited_inputs', {}).get(file_id)
        if file_id is None or not isinstance(record, dict):
            raise EligibilityError(f'File {file_id!r} is not an audited input for {source_id}')
        return record

    @contextmanager
    def open_audited_input(self, source_id, file_id, mode='benchmark'):
        """Expose a verified audited file for source-native research or ingestion.

        This does not authorize model fitting; use load_training_data for training.
        """
        record = self.file_record(source_id, file_id, mode)
        with verified_file(self.root / 'data', record, ('raw',)) as stream:
            yield stream

    def inspect_file(self, source_id, file_id, mode='benchmark'):
        """Validate file identity without exposing or processing source rows."""
        record = self.file_record(source_id, file_id, mode)
        with self.open_audited_input(source_id, file_id, mode):
            pass
        return {'source_id': source_id, 'file_id': file_id, 'mode': mode, 'verified': True, **record}

    def authorize_contract(self, source_id, contract_id, mode='benchmark'):
        source = self.authorize_source(source_id, mode)
        contract = source.get('contracts', {}).get(contract_id)
        if not isinstance(contract, dict):
            raise EligibilityError(f'Unregistered training contract {contract_id!r} for {source_id}')
        if contract.get('enabled') is not True:
            raise EligibilityError(f'Training contract {contract_id} denied: {contract.get("reason", "not approved")}')
        if contract.get('kind') == 'derived_research':
            raise EligibilityError('Derived research requires its dedicated feature builder; generic training and model serving denied')
        features = contract.get('features')
        target = contract.get('target')
        categories = contract.get('categorical_features')
        labels = contract.get('target_values')
        if (not isinstance(features, list) or not features or any(not isinstance(f, str) for f in features)
                or len(set(features)) != len(features) or not isinstance(target, str) or target in features
                or not isinstance(categories, list) or not set(categories).issubset(features)
                or not isinstance(labels, list) or len(labels) != 2 or not contract.get('split_policy')
                or not contract.get('constraints')):
            raise EligibilityError('Incomplete or invalid approved feature/target contract')
        self.file_record(source_id, contract.get('input'), mode)
        return contract

    def authorize_derived_research(self, source_id, contract_id):
        """Authorize a named derived research builder, never a generic training projection."""
        source = self.authorize_source(source_id, 'benchmark')
        contract = source.get('contracts', {}).get(contract_id, {})
        if contract.get('enabled') is not True or contract.get('kind') != 'derived_research':
            raise EligibilityError('Derived research contract is not approved')
        if not contract.get('inputs') or not contract.get('features') or not contract.get('constraints'):
            raise EligibilityError('Incomplete derived research contract')
        for file_id in contract['inputs']:
            self.inspect_file(source_id, file_id)
        return contract

    def load_training_data(self, source_id, contract_id, mode='benchmark'):
        """The active training input entry point. No caller-supplied paths or columns."""
        contract = self.authorize_contract(source_id, contract_id, mode)
        record = self.file_record(source_id, contract['input'], mode)
        import pandas as pd
        features = contract['features']
        target = contract['target']
        with self.open_audited_input(source_id, contract['input'], mode) as stream:
            try:
                frame = pd.read_csv(stream, sep=record['delimiter'], usecols=[*features, target])
            except (ValueError, KeyError) as error:
                raise EligibilityError(f'Approved input does not match the feature contract: {error}') from error
        actual = frame[target].dropna().unique().tolist()
        labels = contract['target_values']
        if (frame.empty or frame[target].isna().any() or set(actual) != set(labels)
                or {type(value) for value in actual} != {type(value) for value in labels}):
            raise EligibilityError('Target values differ from the approved historical outcome contract')
        return TrainingBatch(frame.loc[:, features], frame[target], source_id, contract_id, mode,
                             record['sha256'], contract['split_policy'], tuple(contract['categorical_features']),
                             contract['constraints'])

    def authorize_relationship(self, left, right, keys, mode='benchmark'):
        """Review a source-native relationship. The caller must enforce its stated grain."""
        if len(left) != 2 or len(right) != 2 or isinstance(keys, str):
            raise EligibilityError('Relationships require source/file pairs and an explicit key list')
        self.file_record(*left, mode)
        self.file_record(*right, mode)
        for relationship in self.policy.get('permitted_relationships', []):
            pairs = (tuple(relationship['left']), tuple(relationship['right']))
            if (tuple(left), tuple(right)) in (pairs, pairs[::-1]) and list(keys) == relationship['keys']:
                return relationship
        raise EligibilityError('Relationship denied: source/file/key combination is not approved')

    def model_record(self, model_id, source_id, contract_id, mode='benchmark'):
        """Require current source, exact input contract, evaluation and trusted registry entry."""
        contract = self.authorize_contract(source_id, contract_id, mode)
        policy, models = read_registry(self.root / 'models/v2/registry.json', 'models')
        if policy.get('default') != 'deny_unregistered_or_incompatible_models':
            raise EligibilityError('Model registry default-deny policy missing')
        model = models.get(model_id)
        if not model or model.get('status') != 'approved':
            raise EligibilityError(f'Model {model_id} is unregistered or not approved for 2.0')
        source_hash = self.file_record(source_id, contract['input'], mode)['sha256']
        expected = {'source_id': source_id, 'contract_id': contract_id, 'mode': mode,
                    'features': contract['features'], 'target': contract['target'], 'training_input_sha256': source_hash}
        if any(model.get(key) != value for key, value in expected.items()):
            raise EligibilityError(f'Model {model_id} is incompatible with the requested source or contract')
        if not isinstance(model.get('evaluation'), dict) or not isinstance(model.get('artifact'), dict):
            raise EligibilityError('Model artifact and evaluation fingerprints are required')
        with verified_file(self.root, model['evaluation'], ('analysis', 'results', 'v2')):
            pass
        return model

    @contextmanager
    def open_model(self, model_id, source_id, contract_id, mode='benchmark'):
        """Expose an approved artifact handle only after validation, before deserialization."""
        model = self.model_record(model_id, source_id, contract_id, mode)
        with verified_file(self.root, model['artifact'], ('models', 'v2', 'artifacts')) as stream:
            yield stream

    def load_model(self, model_id, source_id, contract_id, loader, mode='benchmark'):
        """Call a trusted model-format loader on a verified open artifact, never a caller path."""
        with self.open_model(model_id, source_id, contract_id, mode) as stream:
            return loader(stream)

    def verify_all(self):
        """Recheck currently approved historical inputs and enabled training projections."""
        files, batches = [], []
        for source_id, source in self.sources.items():
            if source.get('status') not in AUDITED_STATUSES or 'benchmark' not in source.get('allowed_modes', []):
                continue
            for file_id in source['audited_inputs']:
                files.append(self.inspect_file(source_id, file_id))
            for contract_id, contract in source['contracts'].items():
                if contract.get('enabled') is True:
                    if contract.get('kind') == 'derived_research':
                        self.authorize_derived_research(source_id, contract_id)
                    else:
                        batches.append(self.load_training_data(source_id, contract_id).summary())
        return {'policy_version': '2.0', 'all_verified': True, 'audited_files_verified': len(files),
                'verified_inputs': files, 'enabled_training_projections': batches}

    def status(self):
        return [{'id': key, 'status': source['status'], 'allowed_modes': source.get('allowed_modes', []),
                 'audited_files': list(source.get('audited_inputs', {})),
                 'enabled_contracts': [name for name, contract in source.get('contracts', {}).items() if contract.get('enabled') is True],
                 'deferred_contracts': [name for name, contract in source.get('contracts', {}).items() if contract.get('enabled') is not True]}
                for key, source in self.sources.items()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('status', help='List current source and contract eligibility')
    commands.add_parser('verify-all', help='Recheck all approved local file fingerprints and enabled projections')
    inspect = commands.add_parser('inspect', help='Verify an audited source file fingerprint')
    inspect.add_argument('--file',required=True)
    prepare = commands.add_parser('prepare-training', help='Verify and project an approved historical training input without fitting')
    model = commands.add_parser('check-model', help='Verify a registered, compatible artifact and its evaluation evidence without loading')
    model.add_argument('--model',required=True)
    for sub in (inspect, prepare, model):
        sub.add_argument('--source', required=True)
        sub.add_argument('--mode', choices=['benchmark','operational'], default='benchmark')
    for sub in (prepare, model):
        sub.add_argument('--contract',required=True)
    args = parser.parse_args(argv)
    try:
        guard = EligibilityGuard()
        if args.command == 'status':
            result = guard.status()
        elif args.command == 'verify-all':
            result = guard.verify_all()
        elif args.command == 'inspect':
            result = guard.inspect_file(args.source, args.file, args.mode)
        elif args.command == 'prepare-training':
            result = guard.load_training_data(args.source, args.contract, args.mode).summary()
        else:
            with guard.open_model(args.model, args.source, args.contract, args.mode):
                result = {'model_id': args.model, 'verified': True}
        print(json.dumps(result, indent=2))
        return 0
    except EligibilityError as error:
        print(f'Eligibility denied: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
