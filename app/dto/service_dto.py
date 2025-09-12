from pydantic import BaseModel, Field
import uuid
from typing import Optional, List
from datetime import datetime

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

# --- Additional DTOs for deleted-today endpoint ---
class DeviceBrandBrief(BaseModel):
    name: Optional[str] = None

class BrandBrief(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    service_code: Optional[str] = None
    price: Optional[float] = None
    device_brand: Optional[DeviceBrandBrief] = None

class DeletedServiceWithBrands(BaseModel):
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    conditions: Optional[List[str]] = None
    applied_conditions: Optional[List[str]] = None
    user_id: uuid.UUID
    created_at: Optional[datetime] = None
    trashed_at: Optional[datetime] = None
    brands: List[BrandBrief] = []