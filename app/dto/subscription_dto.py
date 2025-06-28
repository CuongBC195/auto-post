from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime
import uuid


class SubscriptionCreate(BaseModel):
    """
    DTO cho request tạo gói đăng ký người dùng mới.
    """
    user_id: uuid.UUID = Field(..., description="ID của người dùng")
    subscription_id: uuid.UUID = Field(..., description="ID của gói đăng ký (từ bảng subscriptions)")
    start_date: datetime = Field(default_factory=datetime.utcnow, description="Ngày bắt đầu gói")
    end_date: Optional[datetime] = Field(None, description="Ngày kết thúc gói")
    is_active: bool = Field(True, description="Trạng thái kích hoạt")


class SubscriptionRead(BaseModel):
    """
    DTO cho response trả về thông tin gói đăng ký người dùng.
    """
    id: uuid.UUID
    user_id: uuid.UUID
    subscription_id: uuid.UUID
    start_date: datetime
    end_date: Optional[datetime] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SubscriptionPlanRead(BaseModel):
    """
    DTO cho response trả về thông tin gói cước (plan).
    """
    id: uuid.UUID
    name: str
    description: Optional[str] = None
    price: int
    duration_days: int
    max_videos_per_day: int
    max_scheduled_days: int
    max_stored_videos: int
    storage_limit_gb: int
    max_social_accounts: int
    ai_content_generation: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SubscriptionUpdate(BaseModel):
    """
    DTO cho request cập nhật thông tin gói đăng ký người dùng.
    """
    subscription_id: Optional[uuid.UUID] = None
    end_date: Optional[datetime] = None
    is_active: Optional[bool] = None
    
    class Config:
        from_attributes = True