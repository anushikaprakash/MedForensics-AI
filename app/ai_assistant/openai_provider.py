from flask import current_app
from .provider import AIProvider
class OpenAIProvider(AIProvider):
 def check_configuration(self):
  c=current_app.config
  if not c["AI_ENABLED"]:return False,"AI assistance is disabled."
  if not c["OPENAI_API_KEY"]:return False,"OPENAI_API_KEY is missing."
  if not c["OPENAI_MODEL"]:return False,"OPENAI_MODEL is missing."
  return True,"Configured"
 def get_provider_name(self):return "OpenAI"
 def get_model_name(self):return current_app.config["OPENAI_MODEL"] or "Not configured"
 def generate(self,task,context,question=None):
  ok,msg=self.check_configuration()
  if not ok:raise RuntimeError(msg)
  from openai import OpenAI
  from .schemas import AIResponse
  from .prompts import SYSTEM_PROMPT
  client=OpenAI(api_key=current_app.config["OPENAI_API_KEY"],timeout=current_app.config["OPENAI_TIMEOUT_SECONDS"])
  response=client.responses.parse(model=self.get_model_name(),input=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":f"Task: {task}\nQuestion: {question or ''}\n<CASE_DATA>{context}</CASE_DATA>"}],text_format=AIResponse,max_output_tokens=current_app.config["OPENAI_MAX_OUTPUT_TOKENS"])
  data=response.output_parsed.model_dump();data["response_id"]=response.id;data["usage"]={"input_tokens":getattr(response.usage,"input_tokens",None),"output_tokens":getattr(response.usage,"output_tokens",None),"total_tokens":getattr(response.usage,"total_tokens",None)};return data
