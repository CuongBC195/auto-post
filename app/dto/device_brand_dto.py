from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class DeviceBrandBase(BaseModel):
    name: str = Field(..., description="Tên hãng điện thoại")
    user_id: uuid.UUID = Field(..., description="ID của người dùng")

class DeviceBrandCreate(BaseModel):
    name: str = Field(..., description="Tên hãng điện thoại")
    user_id: Optional[uuid.UUID] = None

class DeviceBrandUpdate(BaseModel):
    name: Optional[str] = None

class DeviceBrandRead(DeviceBrandBase):
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
