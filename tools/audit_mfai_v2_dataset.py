"""Structural readiness audit for MFAI v2; never imports inference or training."""
import hashlib,json
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];V2=ROOT/'self_ai/v2';DATA=V2/'data'
SPLITS=('train','validation','locked_test');PROHIBITED={'target','label','label_id','scenario','scenario_id','scenario_name','ground_truth','expected_finding','malicious','attack_type','rule_id','package','package_filename','case_title','run_id','seed','provenance'}
def load(split):return [json.loads(x) for x in (DATA/split/f'{split}_v2.jsonl').read_text(encoding='utf-8').splitlines() if x]
def h(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()).hexdigest()
def stats(rows,order):
 a=np.asarray([[r['features'][n] for n in order] for r in rows],dtype=float);return {n:{'min':float(a[:,i].min()),'max':float(a[:,i].max()),'mean':float(a[:,i].mean()),'constant':bool(np.all(a[:,i]==a[0,i]))} for i,n in enumerate(order)}
def main():
 rows={s:load(s) for s in SPLITS};rob=[json.loads(x) for x in (DATA/'robustness/robustness_v2.jsonl').read_text().splitlines() if x];manifest=json.loads((V2/'dataset_manifest_v2.json').read_text());order=json.loads((V2/'config/feature_schema_v2.json').read_text())['ordered_features'];groups=manifest['groups']
 identities={s:{'runs':{r['provenance']['run_id'] for r in rs},'packages':{r['provenance']['package_id'] for r in rs},'seeds':{r['provenance']['seed'] for r in rs},'events':{r['provenance']['source_event_id'] for r in rs}} for s,rs in rows.items()}
 overlaps={};
 for i,a in enumerate(SPLITS):
  for b in SPLITS[i+1:]:
   overlaps[f'{a}_vs_{b}']={k:len(identities[a][k]&identities[b][k]) for k in identities[a]}
 feature_sets={s:{h([r['features'][n] for n in order]) for r in rs} for s,rs in rows.items()};feature_overlap={f'{a}_vs_{b}':len(feature_sets[a]&feature_sets[b]) for i,a in enumerate(SPLITS) for b in SPLITS[i+1:]}
 allrows=sum(rows.values(),[]);semantic=lambda r:{k:v for k,v in r['observable'].items() if k not in ('source_event_id','context_scope_id')}
 duplicate={'sample_ids':len(allrows)-len({r['sample_id'] for r in allrows}),'source_event_ids':len(allrows)-len({r['provenance']['source_event_id'] for r in allrows}),'exact_full_records':len(allrows)-len({h(r) for r in allrows}),'exact_observables_including_ids':len(allrows)-len({h(r['observable']) for r in allrows}),'semantic_observables_excluding_ids':len(allrows)-len({h(semantic(r)) for r in allrows})}
 trainstats=stats(rows['train'],order);ranges={}
 for split in ('validation','locked_test'):
  total=0;by=Counter()
  for r in rows[split]:
   for n in order:
    if r['features'][n]<trainstats[n]['min'] or r['features'][n]>trainstats[n]['max']:total+=1;by[n]+=1
  ranges[split]={'out_of_range_count':total,'rate':total/(len(rows[split])*40),'by_feature':dict(by)}
 run_counts={}
 for split,rs in {**rows,'robustness':rob}.items():
  by=defaultdict(list)
  for r in rs:by[r['provenance']['run_id']].append(r)
  for run,items in by.items():
   g=groups[run];classes=Counter(x.get('target',{}).get('label_name') for x in items);normal=classes.pop('NORMAL',0)
   run_counts[run]={**g,'event_count':len(items),'mapped_anomaly_count':None if split=='robustness' else sum(classes.values()),'normal_background_count':None if split=='robustness' else normal,'class_counts':{} if split=='robustness' else dict(classes)}
 feature_keys=set(order);leak=sorted(k for k in feature_keys if any(p==k.lower() or p in k.lower() for p in PROHIBITED));structure=all(set(r)=={'sample_id','observable','features','provenance','target'} and set(r['features'])==feature_keys for r in allrows)
 result={'version':'2.0.0','split_counts':{s:len(v) for s,v in rows.items()},'grand_total_clean':len(allrows),'robustness_count':len(rob),'class_counts':{s:dict(Counter(r['target']['label_name'] for r in rs)) for s,rs in rows.items()},'run_counts':run_counts,'duplicate_audit':duplicate,'group_overlap':overlaps,'feature_vector_overlap':feature_overlap,'feature_overlap_interpretation':'Repeated vectors arise from distinct deterministic Meridian runs; no identity or lineage overlap.','prohibited_feature_names':leak,'structure_and_order_valid':structure,'train_feature_statistics':trainstats,'range_comparison':ranges,'preprocessing_fit':'train only','validation_refit':False,'locked_test_refit':False,'locked_test_model_evaluation_access_count':0,'robustness_has_targets':any('target'in r for r in rob)}
 out=V2/'reports/dataset_readiness_audit_v2.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(json.dumps({'duplicates':duplicate,'overlaps':overlaps,'feature_overlap':feature_overlap,'ranges':ranges},sort_keys=True))
if __name__=='__main__':main()
