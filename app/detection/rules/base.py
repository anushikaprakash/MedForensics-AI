from dataclasses import dataclass

@dataclass
class RuleResult:
    title: str; summary: str; explanation: str; severity: str
    supporting_event_ids: list[int]; trigger_conditions: dict; observed_values: dict
    recommended_action: str; confidence: float = 0; confidence_basis: str = ""

class DetectionRule:
    rule_id = "BASE"; name = "Base"; version = "1.0"; category = "Other"
    description = ""; default_severity = "Medium"; required_fields = (); thresholds = {}; enabled = True
    recommended_action = "Review the supporting events and source evidence."
    def evaluate(self, events): return []
    def info(self):
        return {k:getattr(self,k) for k in ("rule_id","name","version","category","description","default_severity","required_fields","thresholds","enabled")}

def text(event): return f"{event.event_action or ''} {event.description or ''}".lower()

def windows(events, minutes):
    stamped = sorted((e for e in events if e.event_timestamp), key=lambda e:(e.event_timestamp,e.id))
    for i, first in enumerate(stamped):
        group = [e for e in stamped[i:] if (e.event_timestamp-first.event_timestamp).total_seconds() <= minutes*60]
        yield group
