from .base import DetectionRule, RuleResult, text, windows
class SuspiciousNetworkActivity(DetectionRule):
    rule_id="NETWORK-001"; name="Suspicious Network Activity"; category="Network"; description="Ten blocked connections from one source IP in five minutes or five unique hosts in ten minutes."; default_severity="High"; required_fields=("timestamp","source IP","blocked action or hostname"); thresholds={"blocked_connections":10,"blocked_minutes":5,"unique_hosts":5,"host_minutes":10}
    def evaluate(self,events):
        network=[e for e in events if e.event_category=="Network" or e.evidence.evidence_type in ("Network Log","Firewall Log")]
        for group in windows(network,10):
            for ip in {e.ip_address for e in group if e.ip_address}:
                same=[e for e in group if e.ip_address==ip]
                blocked=[e for e in same if "block" in text(e) and (same[-1].event_timestamp-same[0].event_timestamp).total_seconds()<=300]
                hosts={e.hostname for e in same if e.hostname}
                if len(blocked)>=10 or len(hosts)>=5:
                    support=blocked if len(blocked)>=10 else same
                    return [RuleResult("Suspicious network activity","Network events met an explicit volume threshold.",f"Source IP {ip} produced {len(blocked)} blocked connection(s) and contacted {len(hosts)} unique hostname(s). This does not establish malicious intent.","High",[e.id for e in support],self.thresholds,{"source_ip":ip,"blocked_count":len(blocked),"target_count":len(hosts)},self.recommended_action)]
        return []
