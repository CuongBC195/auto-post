from pydantic import BaseModel, Field
import uuid
from typing import Optional, List

class ServiceCreate(BaseModel):
    name: str = Field(..., description="Tên dịch vụ")
    conditions: Optional[List[str]] = Field(None, description="Các điều kiện của dịch vụ")
    applied_conditions: Optional[List[str]] = Field(None, description="Các điều kiện đã áp dụng (cố định)")

class ServiceUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Tên dịch vụ")
    conditions: Optional[List[str]] = Field(None, description="Các điều kiện của dịch vụ")
    applied_conditions: Optional[List[str]] = Field(None, description="Các điều kiện đã áp dụng (cố định)")

class ServiceRead(BaseModel):
    id: uuid.UUID
    name: str
    conditions: Optional[List[str]]
    applied_conditions: Optional[List[str]]
    user_id: uuid.UUID
    product_count: int = 0

    class Config:
        from_attributes = True