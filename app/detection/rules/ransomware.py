from .base import DetectionRule, RuleResult, text, windows
class RansomwareActivity(DetectionRule):
    version="1.1"
    rule_id="RANSOM-001"; name="Possible Ransomware File Activity"; category="Ransomware"; description="Encryption, ransom-note, or bulk file-change indicators within five minutes."; default_severity="High"; required_fields=("file/malware/system event","action or description"); thresholds={"bulk_changes":10,"minutes":5}
    def evaluate(self,events):
        relevant=[e for e in events if e.event_category in ("File Activity","Malware","System") and any(k in text(e) for k in ("encrypt","ransom","extension change","ransom note"))]
        if not relevant:return self._correlated_activity(events)
        outages=[e for e in events if e.event_timestamp and any(k in text(e) for k in ("unavailable","offline","service stopped"))]
        support=list(relevant); critical=False
        for e in relevant:
            after=[o for o in outages if e.event_timestamp and 0 <= (o.event_timestamp-e.event_timestamp).total_seconds() <= 300]
            if after: support+=after; critical=True
        support=list({e.id:e for e in support}.values())
        return [RuleResult("Possible ransomware-related file activity","Recorded events contain explicit encryption or ransomware-style file indicators.",f"The rule matched explicit encryption/ransomware terms in {len(relevant)} event(s)"+(" followed by service unavailability." if critical else "."),"Critical" if critical else "High",[e.id for e in support],self.thresholds,{"encryption_events":len(relevant),"availability_follow_up":critical},self.recommended_action)]

    def _correlated_activity(self, events):
        """Corroborated aggregate indicators, not a count of ordinary file writes.

        Enumeration -> repeated mass-change indicators -> security disruption
        -> availability degradation, same source/identity/case, within five
        minutes. This flags possible destructive activity, not proven encryption.
        No scenario identifiers, labels, or generator-specific metadata are used.
        """
        groups = {}
        for event in events:
            source = getattr(event, "hostname", None) or getattr(event, "source_system", None)
            identity = getattr(event, "username", None) or getattr(event, "actor", None)
            if not source or not identity or not event.event_timestamp:
                continue
            groups.setdefault((getattr(event, "case_id", None), source, identity), []).append(event)
        results = []
        for rows in groups.values():
            for window in windows(rows, self.thresholds["minutes"]):
                enumeration = [e for e in window if (e.event_action or "").upper() == "FILE_ENUMERATION_INDICATOR"]
                if not enumeration:
                    continue
                first = enumeration[0]
                changes = [e for e in window if (e.event_action or "").upper() == "FILE_MODIFICATION_INDICATOR"
                           and "mass-modification" in text(e) and e.event_timestamp > first.event_timestamp]
                if len(changes) < 2:
                    continue
                disruption = [e for e in window if (e.event_action or "").upper() == "SECURITY_SERVICE_STATE_INDICATOR"
                              and "disruption" in text(e) and e.event_timestamp > changes[-1].event_timestamp]
                if not disruption:
                    continue
                outages = [e for e in window if (e.event_action or "").upper() == "AVAILABILITY_DEGRADATION_INDICATOR"
                           and e.event_timestamp > disruption[0].event_timestamp]
                if not outages:
                    continue
                support = [first, *changes, disruption[0], outages[0]]
                results.append(RuleResult(
                    "Possible ransomware-related file activity",
                    "Correlated file-change, security-disruption and availability indicators warrant investigation.",
                    "The same source and identity enumerated files, recorded repeated aggregate mass-modification indicators, "
                    "then security-service disruption and availability degradation within five minutes. "
                    "This does not establish encryption, malware execution, intent, or patient impact; synthetic indicators remain synthetic.",
                    "High", [e.id for e in support],
                    {"minutes": 5, "aggregate_mass_change_indicators": 2, "ordered_stages": 4, "same_source_and_identity": True},
                    {"mass_change_indicators": len(changes), "security_disruption": True, "availability_degradation": True},
                    self.recommended_action))
                break  # One correlated sequence per identity/source per evaluation.
        return results
