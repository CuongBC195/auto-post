from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid

class BrandBase(BaseModel):
    name: str = Field(..., description="Tên thương hiệu")
    device_brand: str = Field(..., description="Hãng sản xuất điện thoại")
    warranty: str = Field(..., description="Thông tin bảo hành")
    service_id: uuid.UUID = Field(..., description="ID của dịch vụ liên quan")
    price: Optional[str] = Field(None, description="Giá")
    device_type: Optional[str] = Field(None, description="Tên loại máy")
    color: Optional[str] = Field(None, description="Màu sắc của máy")

class BrandCreate(BaseModel):
    name: Optional[str] = None
    device_brand: Optional[str] = None
    warranty: Optional[str] = None
    service_id: uuid.UUID
    price: Optional[str] = None
    device_type: Optional[str] = None
    color: Optional[str] = None

class BrandUpdate(BaseModel):
    name: Optional[str] = None
    device_brand: Optional[str] = None
    warranty: Optional[str] = None
    price: Optional[str] = None
    device_type: Optional[str] = None
    color: Optional[str] = None
    service_code: Optional[str] = None

class BrandRead(BaseModel):
    id: uuid.UUID
    service_code: str
    name: str
    device_brand: str
    warranty: str
    service_id: uuid.UUID
    device_type: Optional[str]
    color: Optional[str]
    price: Optional[str]
    created_at: datetime
    updated_at: datetime
    class Config:
        from_attributes = True