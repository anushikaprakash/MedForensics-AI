import re
PATTERNS=[(re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"),"[REDACTED EMAIL]"),(re.compile(r"\b(?:password|api[_ -]?key|token|secret)\s*[:=]\s*\S+",re.I),"[REDACTED SECRET]"),(re.compile(r"(?<![\w-])\+?\d(?:[ ()-]*\d){9,}(?![\w-])"),"[REDACTED PHONE]")]
def redact(value):
 text=str(value);applied=False
 for pattern,replacement in PATTERNS:
  text,n=pattern.subn(replacement,text);applied|=bool(n)
 return text,applied
