import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];V2=ROOT/'self_ai/v2';REPORT=json.loads((V2/'reports/dataset_readiness_audit_v2.json').read_text());MANIFEST=json.loads((V2/'dataset_manifest_v2.json').read_text());LABELS={'NORMAL','AUTHENTICATION_ANOMALY','NETWORK_ANOMALY','SUSPICIOUS_EHR_ACCESS','FILE_RANSOMWARE_ACTIVITY','MEDICAL_DEVICE_CONFIGURATION_ACTIVITY','SYSTEM_AVAILABILITY_INCIDENT'}
def test_all_classes_and_counts():
 assert REPORT['split_counts']=={'train':6282,'validation':2307,'locked_test':2307}
 assert all(set(REPORT['class_counts'][s])==LABELS for s in ('train','validation','locked_test'))
 assert min(REPORT['class_counts']['train'][name] for name in LABELS-{'NORMAL'})>=80
 assert min(REPORT['class_counts']['validation'][name] for name in LABELS-{'NORMAL'})>=30
 assert min(REPORT['class_counts']['locked_test'][name] for name in LABELS-{'NORMAL'})>=30
def test_no_identity_or_group_leakage():
 assert all(all(n==0 for n in pair.values()) for pair in REPORT['group_overlap'].values())
 assert REPORT['duplicate_audit']['sample_ids']==REPORT['duplicate_audit']['source_event_ids']==REPORT['duplicate_audit']['exact_full_records']==0
def test_features_and_truth_firewall():
 assert REPORT['structure_and_order_valid'] and not REPORT['prohibited_feature_names']
 assert len(json.loads((V2/'config/feature_schema_v2.json').read_text())['ordered_features'])==40
def test_preprocessing_and_locked_governance():
 state=json.loads((V2/'artifacts/preprocessing_state_v2.json').read_text());access=json.loads((V2/'config/locked_test_access.json').read_text())
 assert state['fitted_on']=='train only' and not REPORT['validation_refit'] and not REPORT['locked_test_refit']
 assert access['access_count']==REPORT['locked_test_model_evaluation_access_count']==0 and not access['access_allowed']
def test_robustness_excluded_and_hashes_match():
 assert REPORT['robustness_count']==205 and not REPORT['robustness_has_targets']
 for split,digest in MANIFEST['hashes'].items():
  path=V2/'data'/split/f'{split}_v2.jsonl' if split!='robustness' else V2/'data/robustness/robustness_v2.jsonl'
  assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
def test_v1_release_hashes_unchanged():
 freeze=json.loads((ROOT/'self_ai/release/mfai_core_v1/final_freeze_manifest.json').read_text());release=ROOT/'self_ai/release/mfai_core_v1'
 assert hashlib.sha256((release/'weights.npz').read_bytes()).hexdigest()==freeze['model_weight_sha256']
 assert hashlib.sha256((release/'preprocessing_state.json').read_bytes()).hexdigest()==freeze['preprocessing_state_sha256']

def test_multiple_runs_and_hard_negative_context_per_class():
 runs=REPORT['run_counts']
 for split in ('train','validation','locked_test'):
  assert all(sum(g['split']==split and name in g['class_counts'] for g in runs.values())>=2 for name in LABELS-{'NORMAL'})
 # Every anomaly scenario retains genuine NORMAL background events; network-only
 # runs provide the important network-without-file-anomaly contrast.
 assert all(g['normal_background_count']>0 for g in runs.values() if g['split']!='robustness')
 assert all('FILE_RANSOMWARE_ACTIVITY' not in g['class_counts'] for g in runs.values() if g['scenario']=='SCN-NETWORK-001')
