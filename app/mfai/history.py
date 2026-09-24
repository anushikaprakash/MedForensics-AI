"""Read-only v3 training provenance. Never opens partition rows or runs training."""
import hashlib
import json
from pathlib import Path

from flask import current_app


ROOT = Path(__file__).resolve().parents[2]
PHASE5 = ROOT / 'self_ai/v3/phase5'
RELEASE = ROOT / 'self_ai/release/mfai_core_v3'
DATASET = ROOT / 'self_ai/v3/release_candidate/manifests/dataset_manifest_v3.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def training_history():
    checks = []
    def check(label, passed):
        checks.append({'label': label, 'passed': bool(passed)})
    try:
        bundle = Path(current_app.config['MFAI_BUNDLE_PATH']).resolve()
        manifest = read(bundle / 'MODEL_BUNDLE_MANIFEST.json')
        freeze = read(PHASE5 / 'FINAL_CANDIDATE_FREEZE.json')
        ledger = read(PHASE5 / 'locked_test_ledger.json')
        dataset = read(DATASET)
        report = read(bundle / 'LOCKED_TEST_FINAL_REPORT.json')
        selected = read(bundle / 'selected_configuration.json')
        candidates = read(bundle / 'candidate_comparison.json')
        architecture = read(bundle / 'architecture.json')
        config = read(bundle / 'training_config.json')
        check('Application uses the final v3 release', current_app.config.get('MFAI_MODEL_VERSION') == 'v3' and bundle == RELEASE.resolve())
        # Only leaf names are allowed; manifest contents cannot select arbitrary paths.
        for name, expected in manifest['files'].items():
            check('Bundle: ' + name, Path(name).name == name and (bundle/name).is_file() and digest(bundle/name) == expected)
        identity = hashlib.sha256(''.join(f'{name}:{manifest["files"][name]}\n' for name in sorted(manifest['files'])).encode()).hexdigest()
        check('Model identity recomputed from bundle hashes', identity == manifest['model_identity_sha256'])
        check('Meridian dataset manifest matches pre-test freeze', digest(DATASET) == freeze['dataset_manifest_sha256'] and dataset['generator_version'] == 'meridian-dataset-lab-3.0.0')
        for name, expected in freeze['files'].items():
            check('Pre-test freeze: ' + name, Path(name).name == name and (bundle/name).is_file() and digest(bundle/name) == expected)
        for name, expected in freeze['runtime_source_hashes'].items():
            path = ROOT / 'self_ai/v3' / name
            check('Frozen runtime: ' + name, Path(name).name == name and path.is_file() and digest(path) == expected)
        candidate = selected['candidate_id']
        check('Candidate selection, configuration and freeze agree', candidate == config['candidate_id'] == freeze['candidate'] == manifest['candidate'] and any(c['candidate_id'] == candidate for c in candidates))
        source = PHASE5 / 'candidates' / candidate
        for name in ('weights.json', 'architecture.json', 'training_config.json'):
            check('Selected training artifact: ' + name, source.parent == PHASE5/'candidates' and digest(source/name) == digest(bundle/name))
        check('Locked report matches recorded ledger hash', digest(bundle/'LOCKED_TEST_FINAL_REPORT.json') == ledger['report_sha256'] == digest(PHASE5/'LOCKED_TEST_FINAL_REPORT.json'))
        check('Evaluation identifies this dataset and model', report['candidate_hash'] == ledger['candidate_hash'] == identity and report['dataset_version'] == dataset['dataset_version'] == '3.0.0')
        check('Evaluation protocol matches frozen protocol', report['evaluation_protocol_hash'] == ledger['evaluation_protocol_hash'] == manifest['files']['EVALUATION_PROTOCOL.json'])
        check('Locked evaluation performed once; no post-test tuning', ledger['access_count'] == ledger['evaluation_count'] == 1 and ledger['post_test_tuning'] == report['post_test_tuning'] == 'NONE')
        return {'verified': all(c['passed'] for c in checks), 'checks': checks,
                'dataset': dataset['dataset_version'], 'generator': dataset['generator_version'],
                'dataset_date': dataset['generated_at'], 'date': report['evaluated_at'],
                'training_date': 'Not separately recorded; final evaluation date shown below',
                'counts': dataset['partition_counts'], 'total': dataset['total_samples'],
                'candidate_count': len(candidates), 'selected': candidate,
                'architecture': architecture['architecture'], 'parameters': architecture['parameter_count'],
                'metrics': report['metrics'], 'hash': identity, 'config': config,
                'candidates': [{'name': c['candidate_id'], 'epochs': c['epochs'], 'best_epoch': c['best_epoch'], 'f1': c['validation']['macro_f1']} for c in candidates]}
    except (OSError, ValueError, KeyError, TypeError):
        check('Required training provenance records readable and consistent', False)
        return {'verified': False, 'checks': checks}
