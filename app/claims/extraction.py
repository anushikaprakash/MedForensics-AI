import ipaddress,re
from datetime import datetime

PATTERNS = {
 "Evidence Number": r"\bEV-\d{4}-\d{4,6}\b", "Event Number": r"\bEN-\d{4}-\d{4,6}\b", "Finding Number": r"\bFD-\d{4}-\d{4,6}\b",
 "Timestamp": r"\b(?:\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:?\d{2})?)?|\d{1,2}:\d{2}\s*(?:AM|PM)?)\b",
 "File Name": r"\b[\w.-]+\.(?:csv|json|txt|log)\b",
}
UNSUITABLE = ("definitely malicious", "legally negligent", "patient was harmed", "committed the crime", "guilty", "innocent", "medical diagnosis", "intentionally caused", "specific person intentionally", "moral")
ACTIONS = ("failed login", "failed authentication", "successfully logged in", "successful login", "accessed", "configuration was changed", "configuration changed", "became unavailable", "file activity", "ransom note")
CATEGORIES = ("authentication", "network", "file activity", "medical device", "ehr access", "system availability", "configuration change")

def unsuitable_reason(text):
    low=text.lower().strip()
    if low.endswith("?"): return "The statement is a question rather than an atomic factual claim."
    if len(low.split()) < 3: return "The claim is too vague for deterministic verification."
    if any(x in low for x in UNSUITABLE): return "The claim requires a subjective, legal, medical, identity, or intent conclusion outside deterministic case records."
    if low.count(" and ") >= 2: return "The claim contains several assertions and should be separated into atomic claims."
    return None

def _add(items,typ,value,required=True):
    normalized=value.strip().lower()
    if normalized and not any(x["element_type"]==typ and x["normalized_value"]==normalized for x in items):
        items.append({"element_type":typ,"element_value":value.strip(),"normalized_value":normalized,"is_required":required,"extraction_method":"Deterministic Regex/Dictionary"})

def extract_elements(text, case=None):
    items=[]
    for typ,pattern in PATTERNS.items():
        for value in re.findall(pattern,text,re.I): _add(items,typ,value)
    for token in re.findall(r"(?<![\w:])(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}|\b(?:\d{1,3}\.){3}\d{1,3}\b",text,re.I):
        try: ipaddress.ip_address(token); _add(items,"IP Address",token)
        except ValueError: pass
    low=text.lower()
    for action in ACTIONS:
        if action in low: _add(items,"Event Action",action)
    for category in CATEGORIES:
        if category in low: _add(items,"Event Category",category,False)
    if case:
        known=[]
        for event in case.normalized_events:
            known.extend((("Username",event.username),("Hostname",event.hostname),("Device ID",event.device_id),("Source System",event.source_system)))
        for typ,value in known:
            if value and re.search(rf"(?<![\w-]){re.escape(value)}(?![\w-])",text,re.I): _add(items,typ,value)
        for evidence in case.evidence_items:
            if evidence.original_filename.lower() in low:_add(items,"File Name",evidence.original_filename)
    account=re.search(r"\b(?:account|user(?:name)?)\s+([a-z][\w.-]{2,})",text,re.I)
    if account:_add(items,"Username",account.group(1))
    device=re.search(r"\b(?:device(?: id)?|host(?:name)?)\s+([a-z0-9][\w.-]{2,})",text,re.I)
    if device:_add(items,"Device ID" if "device" in device.group(0).lower() else "Hostname",device.group(1))
    return items

def parse_claim_time(value):
    for fmt in ("%Y-%m-%dT%H:%M:%S%z","%Y-%m-%d %H:%M:%S","%Y-%m-%d","%I:%M %p","%H:%M"):
        try:return datetime.strptime(value.replace("Z","+0000"),fmt)
        except ValueError:continue
    return None
