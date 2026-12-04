from typing import Any, Dict, List, Optional
from pydantic import BaseModel

class Meta(BaseModel):
    query: Dict[str, Any]
    generated_at: str
    metric_version: str

class DataResponse(BaseModel):
    data: List[Dict[str, Any]]
    meta: Meta
