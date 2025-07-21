from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class BrandCreate(BaseModel):
    name: str = Field(..., description="Tên thương hiệu")
    warranty: str = Field(..., description="Bảo hành")
    service_id: uuid.UUID = Field(..., description="ID dịch vụ liên kết")

class BrandUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Tên thương hiệu")
    warranty: Optional[str] = Field(None, description="Bảo hành")

class BrandRead(BaseModel):
    id: uuid.UUID
    name: str
    warranty: str
    service_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    class Config:
        from_attributes = True 