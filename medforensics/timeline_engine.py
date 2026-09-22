from datetime import datetime

def generate_timeline(records):
    def key(r):
        try: return datetime.fromisoformat(str(r.get("timestamp", "")).replace("Z", "+00:00"))
        except ValueError: return datetime.max
    return sorted(records, key=key)
