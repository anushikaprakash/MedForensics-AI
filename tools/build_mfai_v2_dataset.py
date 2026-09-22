"""Build the group-separated MFAI v2 dataset; performs no model training."""
import hashlib,json,shutil,subprocess,sys,tempfile
from collections import Counter
from io import BytesIO
from pathlib import Path
import numpy as np
from app import create_app
from app.cases.services import create_case
from app.evidence.meridian_import import validate_package,import_package_to_case
from app.extensions import db
from app.investigation.pipeline import run_forensic_pipeline
from app.models import NormalizedEvent,User
from self_ai.integration.adapter import adapt_normalized_event
from self_ai.integration.context_builder import MedForensicsContextBuilder
from self_ai.src.inference.input_adapter import adapt_input
from self_ai.src.data_generation.features import extract_features
from self_ai.src.preprocessing.feature_extractor import COUNT_FEATURES
from tools.run_meridian_external_evaluation import expected_label

ROOT=Path(__file__).resolve().parents[1];V2=ROOT/'self_ai/v2';DATA=V2/'data'
PROTOCOL=json.loads((V2/'config/dataset_protocol_v2.json').read_text())
LABELS=['NORMAL','AUTHENTICATION_ANOMALY','NETWORK_ANOMALY','SUSPICIOUS_EHR_ACCESS','FILE_RANSOMWARE_ACTIVITY','MEDICAL_DEVICE_CONFIGURATION_ACTIVITY','SYSTEM_AVAILABILITY_INCIDENT']
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(path,x):path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(canon(x)+b'\n')
def main():
 if DATA.exists():shutil.rmtree(DATA)
 records={k:[] for k in ('train','validation','locked_test')};robust=[];groups={}
 with tempfile.TemporaryDirectory(prefix='mfai-v2-',ignore_cleanup_errors=True) as td:
  t=Path(td);app=create_app({'TESTING':True,'SECRET_KEY':'v2','SQLALCHEMY_DATABASE_URI':f"sqlite:///{(t/'med.db').as_posix()}",'UPLOAD_FOLDER':str(t/'uploads'),'WTF_CSRF_ENABLED':False})
  with app.app_context():
   db.create_all();u=User(username='v2-builder',display_name='V2 Dataset Builder',role='Administrator',is_active=True);u.set_password('V2 phase one only!');db.session.add(u);db.session.commit();idx=0
   plan=[(split,scenario,seed) for split,pools in PROTOCOL['expanded_seed_ranges'].items() for scenario,bounds in pools.items() for seed in range(bounds[0],bounds[1]+1)]+[('robustness',s,4400+i) for i,s in enumerate(PROTOCOL['robustness_scenarios'],1)]
   for split,scenario,seed in plan:
    idx+=1;p=t/f'{idx}.zip';e=t/f'{idx}.json';cmd=[sys.executable,'-m','tools.pass_c_generate_meridian','--scenario',scenario,'--seed',str(seed),'--package',str(p),'--evaluation',str(e),'--database',str(t/'meridian.db'),'--storage',str(t/'meridian')];subprocess.run(cmd,cwd=ROOT,check=True,capture_output=True)
    meta=json.loads(e.read_text());case=create_case(title='V2 dataset collection',hospital_name='Meridian Care Hospital',incident_type='Other',description='V2 dataset generation',status='Open',priority='Medium',investigator_name=u.display_name);db.session.commit();imp=import_package_to_case(validate_package(BytesIO(p.read_bytes())),case,u);run_forensic_pipeline(case,u)
    events=db.session.scalars(db.select(NormalizedEvent).where(NormalizedEvent.case_id==case.id).order_by(NormalizedEvent.event_timestamp,NormalizedEvent.id)).all();groups[meta['run_id']]={'split':split,'scenario':scenario,'seed':seed,'package_id':meta['package_id'],'package_sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    builder=MedForensicsContextBuilder(db.session,max_context_minutes=15)
    for ev in events:
     current=adapt_normalized_event(ev);prior=[adapt_normalized_event(x) for x in builder.build(ev)];adapted=adapt_input(current,prior);features=extract_features(adapted.event.extractor_event,[x.extractor_event for x in adapted.prior_events]);base={'sample_id':f"V2-{ev.event_number}",'observable':{k:v for k,v in current.items() if k not in ('context_scope_id',)},'features':features,'provenance':{'generator':'final_meridian','run_id':meta['run_id'],'package_id':meta['package_id'],'seed':seed,'source_event_id':ev.event_number,'feature_schema_version':'2.0.0'}}
     if split=='robustness':base['evaluation_status']='ROBUSTNESS_ONLY';base['provenance']['robustness_type']=scenario;robust.append(base)
     else:base['target']={'label_name':expected_label(scenario,ev.event_action),'label_id':LABELS.index(expected_label(scenario,ev.event_action))};records[split].append(base)
   db.session.remove();db.drop_all();db.engine.dispose()
 for split,rows in records.items():
  path=DATA/split/f'{split}_v2.jsonl';path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b''.join(canon(r)+b'\n' for r in rows))
 rp=DATA/'robustness/robustness_v2.jsonl';rp.parent.mkdir(parents=True,exist_ok=True);rp.write_bytes(b''.join(canon(r)+b'\n' for r in robust))
 train=records['train'];params={n:{'minimum':float(np.log1p(min(r['features'][n] for r in train))),'maximum':float(np.log1p(max(r['features'][n] for r in train)))} for n in COUNT_FEATURES};write(V2/'artifacts/preprocessing_state_v2.json',{'version':'2.0.0','fitted_on':'train only','log_transform':'log1p','out_of_range_policy':'allow; never refit or clip','count_features':params})
 write(V2/'config/label_map_v2.json',{'version':'2.0.0','labels':[{'id':i,'name':n} for i,n in enumerate(LABELS)]});feature_order=list(train[0]['features']);write(V2/'config/feature_schema_v2.json',{'version':'2.0.0','feature_count':40,'ordered_features':feature_order})
 files={s:str(DATA/s/f'{s}_v2.jsonl') for s in records};files['robustness']=str(rp);counts={s:len(v) for s,v in records.items()};manifest={'dataset_version':'2.0.0','schema_version':'2.0.0','feature_version':'2.0.0','label_version':'2.0.0','generator':'final_meridian','split_counts':counts,'robustness_count':len(robust),'class_counts':{s:dict(Counter(r['target']['label_name'] for r in rows)) for s,rows in records.items()},'group_count':len(groups),'groups':groups,'excluded_historical_sources':['Dataset v1','meridian_external_v1'],'hashes':{k:digest(Path(v)) for k,v in files.items()},'no_training':True,'locked_test_accessed':False};manifest['manifest_sha256']=hashlib.sha256(canon(manifest)).hexdigest();write(V2/'dataset_manifest_v2.json',manifest);print(json.dumps({'split_counts':counts,'robustness':len(robust),'groups':len(groups),'manifest_sha256':manifest['manifest_sha256']},sort_keys=True))
if __name__=='__main__':main()
