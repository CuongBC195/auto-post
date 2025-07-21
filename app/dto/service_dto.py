from pydantic import BaseModel, Field
import uuid
from typing import Optional

class ServiceCreate(BaseModel):
    name: str = Field(..., description="Tên dịch vụ")

class ServiceUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Tên dịch vụ")

class ServiceRead(BaseModel):
    id: uuid.UUID
    name: str
    user_id: uuid.UUID

    class Config:
        orm_mode = True 