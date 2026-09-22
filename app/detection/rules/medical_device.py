from .base import DetectionRule, RuleResult, text
class DeviceConfigurationChange(DetectionRule):
    rule_id="DEVICE-001"; name="Medical Device Configuration Change"; category="Medical Device"; description="Explicit configuration, firmware, calibration, access-control, or mode changes in medical-device evidence."; required_fields=("medical-device context","configuration action"); thresholds={"explicit_change":1}
    def evaluate(self,events):
        matched=[e for e in events if (e.event_category in ("Medical Device","Configuration Change") or e.evidence.evidence_type=="Medical Device Log") and any(k in text(e) for k in ("config_change","configuration change","firmware","calibration","mode changed","access-control"))]
        if not matched:return []
        return [RuleResult("Medical-device configuration change detected","Recorded medical-device evidence contains an explicit configuration-change event.",f"The rule matched {len(matched)} configuration-change event(s). It makes no medical or patient-impact conclusion.","Medium",[e.id for e in matched],self.thresholds,{"event_count":len(matched)},self.recommended_action)]
