

from typing import Any, Dict
from pydantic import BaseModel

class SuccessResponse(BaseModel):
    data: Dict[str, Any]
    message: str

  
class ErrorResponse(BaseModel):
    error_code: str
    message: str
    status_code: int
