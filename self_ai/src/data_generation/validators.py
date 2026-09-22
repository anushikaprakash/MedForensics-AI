"""Dataset invariants and prohibited-artifact checks."""

EXPECTED_LABELS={"NORMAL","AUTHENTICATION_ANOMALY","NETWORK_ANOMALY","SUSPICIOUS_EHR_ACCESS","FILE_RANSOMWARE_ACTIVITY","MEDICAL_DEVICE_CONFIGURATION_ACTIVITY","SYSTEM_AVAILABILITY_INCIDENT"}
PROHIBITED_FEATURES={"target_label","label_id","label_name","ground_truth","scenario_code","scenario_name","incident_type","annotation_reason","annotation_basis","rule_id","rule_final_classification","pretrained_embedding"}


def validate_records(records, feature_names):
    errors=[]
    if not records: errors.append("dataset is empty")
    for row in records:
        if row["target"]["label_name"] not in EXPECTED_LABELS: errors.append("invalid label")
        if row["provenance"].get("synthetic") is not True: errors.append("non-synthetic sample")
        if set(row["features"]) != set(feature_names): errors.append("feature schema mismatch")
        leaked=PROHIBITED_FEATURES & set(row["features"])
        if leaked: errors.append(f"leakage fields: {sorted(leaked)}")
        if any(value is None for value in row["features"].values()): errors.append("null feature")
    if errors: raise ValueError("Dataset validation failed: "+"; ".join(sorted(set(errors))))
    return {"valid_schema":True,"synthetic_only":True,"invalid_labels":0,"missing_required_fields":0,"leakage_fields_detected":[]}
