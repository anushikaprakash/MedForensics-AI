from pydantic import BaseModel,Field
class AIResponse(BaseModel):
 title:str;summary:str;detailed_analysis:str|None=None;evidence_gaps:list[str]=Field(default_factory=list);recommended_next_steps:list[str]=Field(default_factory=list);suggested_questions:list[str]=Field(default_factory=list);limitations:list[str]=Field(default_factory=list);answer:str|None=None;source_references:list[str]=Field(default_factory=list)
