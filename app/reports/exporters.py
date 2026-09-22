import json
def dumps(value):return json.dumps(value,ensure_ascii=False,indent=2,default=str)
