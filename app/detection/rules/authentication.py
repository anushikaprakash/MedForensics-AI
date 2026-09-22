from .base import DetectionRule, RuleResult, text, windows

def _authentication_event(e):
    value = text(e)
    return e.event_category == "Authentication" and ("login" in value or "auth" in value)


def failed(e): return _authentication_event(e) and "fail" in text(e)
def success(e): return _authentication_event(e) and any(x in text(e) for x in ("success","allowed","authorized","succeeded"))

class RepeatedFailedLogins(DetectionRule):
    rule_id="AUTH-001"; name="Repeated Failed Logins"; category="Authentication"; description="Five failed login events sharing an identifier within ten minutes."; required_fields=("timestamp","authentication action","username/IP/hostname"); thresholds={"failures":5,"minutes":10}
    def evaluate(self, events):
        candidates=[e for e in events if failed(e)]
        for group in windows(candidates,10):
            for field in ("username","ip_address","hostname"):
                by={}
                for e in group:
                    value=getattr(e,field)
                    if value: by.setdefault(value,[]).append(e)
                for value,matched in by.items():
                    if len(matched)>=5:
                        severity="High" if len(matched)>=10 else "Medium"
                        return [RuleResult("Repeated failed authentication attempts",f"{len(matched)} failed logins share {field} {value}.",f"The rule observed {len(matched)} failed login events within 10 minutes using {field} {value}. Supporting events: {', '.join(e.event_number for e in matched)}.",severity,[e.id for e in matched],self.thresholds,{"count":len(matched),field:value},self.recommended_action)]
        return []

class FailedThenSuccess(DetectionRule):
    rule_id="AUTH-002"; name="Failed Logins Followed by Success"; category="Authentication"; description="Three failed logins followed by success for the same user and IP or hostname within fifteen minutes."; default_severity="High"; required_fields=("timestamp","username","IP or hostname"); thresholds={"failures":3,"minutes":15}
    def evaluate(self, events):
        ordered=sorted((e for e in events if e.event_timestamp),key=lambda e:(e.event_timestamp,e.id))
        for ok in [e for e in ordered if success(e) and e.username]:
            prior=[e for e in ordered if failed(e) and e.username==ok.username and e.event_timestamp<=ok.event_timestamp and (ok.event_timestamp-e.event_timestamp).total_seconds()<=900 and ((e.ip_address and e.ip_address==ok.ip_address) or (e.hostname and e.hostname==ok.hostname))]
            if len(prior)>=3:
                support=prior+[ok]
                return [RuleResult("Failed logins followed by successful access",f"{len(prior)} failures were followed by a successful login.",f"This sequence may indicate credential guessing or unauthorized access and requires investigator review. The events share username {ok.username}; success event {ok.event_number} followed {len(prior)} failures within 15 minutes.","High",[e.id for e in support],self.thresholds,{"failed_count":len(prior),"success_event":ok.event_number,"username":ok.username},self.recommended_action)]
        return []
