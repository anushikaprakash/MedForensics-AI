"""Training-free feature/label contingency checks for obvious shortcuts."""

from collections import Counter


AUDITED_FEATURES=("authentication_failure_indicator","connection_blocked_indicator","category_ehr_access","category_file_activity","category_malware","configuration_change_indicator","availability_failure_indicator")


def audit_shortcuts(records):
    results={}; suspicious=[]
    for feature in AUDITED_FEATURES:
        positive=[r for r in records if r["features"][feature]==1]
        distribution=dict(sorted(Counter(r["target"]["label_name"] for r in positive).items()))
        dominant=max(distribution.values(),default=0); ratio=dominant/len(positive) if positive else 0.0
        results[feature]={"positive_samples":len(positive),"label_counts":distribution,"dominant_label_ratio":round(ratio,6),"deterministic_single_label":len(distribution)==1 and bool(positive)}
        if results[feature]["deterministic_single_label"]: suspicious.append(feature)
    return {"audited_features":results,"deterministic_single_label_features":suspicious,"model_training_used":False,"interpretation":"A deterministic single-label flag is a shortcut warning, not a model metric."}
