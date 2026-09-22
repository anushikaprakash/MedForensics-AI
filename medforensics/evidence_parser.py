import json
from pathlib import Path
import pandas as pd

FIELDS = ["timestamp","source","event_type","user","source_ip","destination_ip","hostname","process_name","action","details"]

def parse_evidence(path):
    path = Path(path)
    if path.suffix.lower() == ".csv": records = pd.read_csv(path).fillna("").to_dict("records")
    elif path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8")); records = data if isinstance(data, list) else data.get("events", [])
    else: raise ValueError("Only CSV and JSON evidence is supported")
    return [{**{k: str(r.get(k, "")) for k in FIELDS}, "raw_record": json.dumps(r, default=str)} for r in records]
