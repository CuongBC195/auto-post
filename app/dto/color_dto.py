from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid


class ColorCreate(BaseModel):
    """
    DTO cho request tạo màu sắc mới.
    """
    name: str = Field(..., description="Tên màu sắc")


class ColorUpdate(BaseModel):
    """
    DTO cho request cập nhật màu sắc.
    """
    name: Optional[str] = Field(None, description="Tên màu sắc")


class ColorRead(BaseModel):
    """
    DTO cho response trả về thông tin màu sắc.
    """
    id: uuid.UUID
    name: str
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True