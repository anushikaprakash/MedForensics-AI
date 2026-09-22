from abc import ABC,abstractmethod
class AIProvider(ABC):
 @abstractmethod
 def generate(self,task,context,question=None):...
 def check_configuration(self):return True,"Configured"
 def get_provider_name(self):return self.__class__.__name__
 def get_model_name(self):return "test-model"
class FakeAIProvider(AIProvider):
 def __init__(self,mode="success"):self.mode=mode
 def generate(self,task,context,question=None):
  if self.mode!="success":raise RuntimeError("Synthetic provider failure")
  refs=[]
  if context["findings"]:refs=[context["findings"][0]["finding_number"]]
  elif context["events"]:refs=[context["events"][0]["event_number"]]
  answer="Insufficient evidence to determine." if question and "unsupported" in question.lower() else "The available structured evidence supports this synthetic assistance."
  return {"title":task,"summary":answer,"detailed_analysis":answer,"evidence_gaps":["Additional corroborating records may be required."],"recommended_next_steps":["Review linked source records."],"suggested_questions":["Are additional authentication records available?"],"limitations":["AI-generated assistance; not original evidence."],"answer":answer,"source_references":refs,"response_id":"fake-response","usage":{"input_tokens":10,"output_tokens":10,"total_tokens":20}}
