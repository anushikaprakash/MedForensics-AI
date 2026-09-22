import hashlib,json
def snapshot_hash(context):return hashlib.sha256(json.dumps(context,sort_keys=True,separators=(",",":"),default=str).encode()).hexdigest()
