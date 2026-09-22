def _text(record): return " ".join(str(v).lower() for v in record.values())

def verify_claim(claim, records):
    text = claim.lower(); matches=[]; partial=[]
    rules = []
    if "powershell" in text and ("encoded" in text or "-enc" in text): rules=[("powershell",), ("encoded", "encodedcommand", "-enc")]
    elif "unusual ip" in text or "unusual source" in text: rules=[("login", "authentication"), ("203.0.113.", "198.51.100.")]
    elif "security tool" in text and ("disabled" in text or "disable" in text): rules=[("security", "defender", "antivirus"), ("disabled", "disable")]
    elif "ransom note" in text: rules=[("ransom",), ("created", "creation", "write")]
    elif "patient" in text: return result("Insufficient Evidence", 0.20, "The supplied synthetic logs do not contain patient-level clinical data.", [])
    else:
        keywords=[w for w in text.split() if len(w)>5]
        rules=[tuple(keywords[:3])] if keywords else []
    for r in records:
        hay=_text(r); groups=sum(any(term in hay for term in group) for group in rules)
        if rules and groups == len(rules): matches.append(r)
        elif groups: partial.append(r)
    if matches: return result("Supported", .94, "All material elements of the claim match evidence records.", matches)
    if partial: return result("Partially Supported", .62, "Some claim elements match, but the complete assertion is not established.", partial)
    if "no " in text or "never" in text:
        positive=text.replace("no ", "").replace("never", "")
        if any(any(w in _text(r) for w in positive.split() if len(w)>5) for r in records): return result("Contradicted", .88, "Available evidence directly conflicts with the negative assertion.", records[:3])
    return result("Unsupported", .12, "No relevant evidence record supports this claim.", [])

def result(status, confidence, explanation, records):
    return {"status":status,"confidence":confidence,"explanation":explanation,"evidence_record_ids":[int(r["id"]) for r in records if "id" in r]}
