from .registry import enabled_rules
from .scoring import confidence_for
def execute(events):
    results=[]; warnings=[]
    for rule in enabled_rules():
        try: values=rule.evaluate(events)
        except Exception: warnings.append(f"{rule.rule_id} could not be evaluated safely."); continue
        for value in values:
            support=[e for e in events if e.id in value.supporting_event_ids]
            if not support: warnings.append(f"{rule.rule_id} returned no valid supporting events."); continue
            value.confidence,value.confidence_basis=confidence_for(support,len(support)>1,bool(any(e.username or e.ip_address for e in support)))
            results.append((rule,value,support))
    return results,warnings
