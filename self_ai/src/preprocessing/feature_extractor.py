"""Schema-ordered feature extraction and raw contract validation."""

import json
from pathlib import Path
from datetime import datetime

import numpy as np

from .encoders import encode_hour,encode_weekday,validate_one_hot
from .transforms import log1p_nonnegative


COUNT_FEATURES=("same_identity_auth_failures_15m","same_ip_network_events_10m","distinct_hostnames_same_ip_10m","ehr_access_events_same_identity_10m","file_change_events_same_host_5m","same_source_system_events_10m")
CATEGORY_FEATURES=("category_authentication","category_network","category_file_activity","category_medical_device","category_ehr_access","category_system","category_malware","category_configuration_change","category_other")
SEVERITY_FEATURES=("severity_informational","severity_low","severity_medium","severity_high","severity_critical","severity_unknown")
BINARY_FEATURES=("after_hours","weekend","timestamp_missing",*CATEGORY_FEATURES,*SEVERITY_FEATURES,"username_present","actor_present","ip_address_present","hostname_present","device_id_present","ip_is_private","authentication_failure_indicator","authentication_success_indicator","connection_blocked_indicator","scheduled_authorized_context","configuration_change_indicator","availability_failure_indicator")
PROHIBITED_NAMES={"target","target_label","label_id","label_name","scenario_id","scenario_code","annotation_basis","ground_truth_event_role","rule_id","rule_final_classification","provenance"}


def load_feature_contract(path):
    schema=json.loads(Path(path).read_text(encoding="utf-8"));features=sorted(schema["features"],key=lambda item:item["order"])
    names=[item["name"] for item in features]
    if len(names)!=schema["feature_count"] or len(names)!=len(set(names)): raise ValueError("invalid feature schema")
    if PROHIBITED_NAMES & set(names): raise ValueError("leakage field in schema")
    return schema,names


def validate_raw_features(features,feature_order):
    if set(features)!=set(feature_order): raise ValueError("record feature set does not match schema")
    for name in BINARY_FEATURES:
        if features[name] not in (0,1): raise ValueError(f"invalid binary value for {name}")
    validate_one_hot([features[name] for name in CATEGORY_FEATURES],"category one-hot")
    validate_one_hot([features[name] for name in SEVERITY_FEATURES],"severity one-hot")
    for name in COUNT_FEATURES:
        value=features[name]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or value<0: raise ValueError(f"invalid sequential count for {name}")


def ordered_unscaled_vector(record,feature_order):
    features=record["features"];validate_raw_features(features,feature_order)
    timestamp=record["observable"].get("event_timestamp")
    if timestamp:
        parsed=datetime.fromisoformat(timestamp.replace("Z","+00:00"));hour=encode_hour(parsed.hour);weekday=encode_weekday(parsed.weekday())
        expected=(hour[0],hour[1],weekday[0],weekday[1])
        actual=tuple(float(features[name]) for name in ("hour_sin","hour_cos","weekday_sin","weekday_cos"))
        if any(abs(a-b)>1e-12 for a,b in zip(actual,expected)) or features["timestamp_missing"]!=0: raise ValueError("cyclical timestamp features do not match observable timestamp")
    elif features["timestamp_missing"]!=1: raise ValueError("missing timestamp indicator mismatch")
    values=[]
    for name in feature_order:
        value=log1p_nonnegative(features[name]) if name in COUNT_FEATURES else float(features[name])
        values.append(value)
    array=np.asarray(values,dtype=np.float64)
    if not np.isfinite(array).all(): raise ValueError("non-finite feature value")
    return array
