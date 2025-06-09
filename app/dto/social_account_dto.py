from typing import Optional
import uuid  # Added import
from datetime import datetime  # Added import
from pydantic import BaseModel, Field


class SocialAccountResponse(BaseModel):
    """
    DTO cho response trả về thông tin tài khoản mạng xã hội.
    """
    id: uuid.UUID  # Changed from str to uuid.UUID
    platform: str
    account_name: str
    account_id: str
    is_active: bool
    created_at: datetime  # Changed from str to datetime.datetime
    
    class Config:
        from_attributes = True
