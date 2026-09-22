def text(value,default="Not recorded"):return str(value) if value not in (None,"") else default
def date(value):return value.isoformat() if value else "Not recorded"
def filesize(value):return f"{value:,} bytes" if value is not None else "Not recorded"
