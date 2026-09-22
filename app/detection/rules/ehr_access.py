from .base import DetectionRule, RuleResult, text, windows
class AbnormalEHRAccess(DetectionRule):
    rule_id="EHR-001"; name="Abnormal EHR Access"; category="EHR Access"; description="Ten EHR events in ten minutes, off-hours EHR access, or an explicit abnormal/bulk-access indicator."; default_severity="High"; required_fields=("EHR category","timestamp or explicit indicator"); thresholds={"events":10,"minutes":10,"off_hours":"22:00-05:00"}
    def evaluate(self,events):
        ehr=[e for e in events if e.event_category=="EHR Access"]
        explicit=[e for e in ehr if any(k in text(e) for k in ("abnormal","bulk","unauthorized","export attempt"))]
        off=[e for e in ehr if e.event_timestamp and (e.event_timestamp.hour>=22 or e.event_timestamp.hour<5)]
        bulk=next((g for g in windows(ehr,10) if len(g)>=10),[])
        support=list({e.id:e for e in explicit+off+list(bulk)}.values())
        if not support:return []
        met=[]
        if explicit:met.append("explicit abnormal or bulk-access indicator")
        if off:met.append("access during configured off-hours")
        if bulk:met.append("10 or more EHR events within 10 minutes")
        return [RuleResult("Abnormal EHR access pattern","EHR activity met a transparent abnormal-access threshold.","Threshold(s) met: "+"; ".join(met)+". No patient names or clinical contents were inspected.","High",[e.id for e in support],self.thresholds,{"matched_conditions":met,"event_count":len(support)},self.recommended_action)]
