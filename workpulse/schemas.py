from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field
class Extraction(BaseModel):
    employee_hint: Optional[str]=None; project_hint: Optional[str]=None; title: str; description: str
    action: Literal["STARTED","IN_PROGRESS","COMPLETED","BLOCKED","PENDING","UNKNOWN"]="UNKNOWN"; confidence: float=Field(ge=0,le=1,default=.5)
class LinkResult(BaseModel): project_id: Optional[int]=None; related_task_id: Optional[int]=None; confidence: float=0.0; requires_review: bool=False
class Verification(BaseModel): status: Literal["VERIFIED","PARTIALLY_VERIFIED","UNVERIFIED"]; explanation: str
