from .base import DetectionRule, RuleResult, text, windows
class SystemAvailability(DetectionRule):
    rule_id="SYSTEM-001"; name="System or Service Unavailability"; category="System Availability"; description="Explicit service stopped, unavailable, offline, connection-lost, or disconnected events grouped within ten minutes."; default_severity="Medium"; required_fields=("availability action or description",); thresholds={"minutes":10,"events":1}
    def evaluate(self,events):
        matched=[e for e in events if any(k in text(e) for k in ("service_unavailable","service unavailable","server unavailable","connection_lost","connection lost","system offline","application unavailable","device disconnected","service stopped"))]
        if not matched:return []
        group=max(windows(matched,10),key=len,default=[]) or matched
        sources={e.source_system for e in group if e.source_system}; severity="Critical" if len(sources)>=3 else "High" if len(sources)>=2 else "Medium"
        return [RuleResult("Hospital system availability disruption",f"{len(group)} availability event(s) affected {len(sources)} recorded system(s).",f"The rule grouped explicit availability indicators within 10 minutes across: {', '.join(sorted(sources)) or 'an unspecified source'}. No patient impact is inferred.",severity,[e.id for e in group],self.thresholds,{"event_count":len(group),"systems":sorted(sources)},self.recommended_action)]
