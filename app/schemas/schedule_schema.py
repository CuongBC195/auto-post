from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel


class PlatformScheduleItem(BaseModel):
    """Item mô tả lịch đăng cho một tài khoản nền tảng."""
    social_account_id: UUID
    platform: str  # facebook, instagram, ... (redundant but convenient)
    scheduled_at: datetime
    platform_specific_data: Optional[dict] = None


class PostScheduleRequest(BaseModel):
    """Request body cho endpoint lập lịch đăng bài."""
    items: List[PlatformScheduleItem]


class PlatformPostResponse(BaseModel):
    id: UUID
    post_id: UUID
    social_account_id: UUID
    platform: str
    status: str
    scheduled_at: Optional[datetime] = None
    generated_content: Optional[str] = None
    post_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True
