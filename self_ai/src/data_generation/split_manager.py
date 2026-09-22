"""Deterministic scenario-grouped 70/15/15 partition assignment."""

import hashlib


def assign_splits(instances, master_seed):
    by_family={}
    for item in instances: by_family.setdefault(item["family_id"],[]).append(item)
    assignments={}
    for family, members in sorted(by_family.items()):
        ranked=sorted(members,key=lambda x:hashlib.sha256(f"{master_seed}|{family}|{x['replay_lineage_id']}".encode()).hexdigest())
        total=len(ranked); train=max(1,round(total*.70)); validation=max(1,round(total*.15))
        if train+validation>=total: train=max(1,total-2); validation=1
        for index,item in enumerate(ranked): assignments[item["scenario_instance_id"]]="train" if index<train else "validation" if index<train+validation else "test"
    return assignments


def overlap_report(records):
    groups={name:{r["provenance"]["scenario_instance_id"] for r in records if r["split"]==name} for name in ("train","validation","test")}
    lineages={name:{r["provenance"]["replay_lineage_id"] for r in records if r["split"]==name} for name in ("train","validation","test")}
    return {"scenario":{"train_validation":len(groups["train"]&groups["validation"]),"train_test":len(groups["train"]&groups["test"]),"validation_test":len(groups["validation"]&groups["test"])},"replay_lineage":{"train_validation":len(lineages["train"]&lineages["validation"]),"train_test":len(lineages["train"]&lineages["test"]),"validation_test":len(lineages["validation"]&lineages["test"])}}
