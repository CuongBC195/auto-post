from typing import Optional
import uuid  # Added import
from datetime import datetime  # Added import
from pydantic import BaseModel, Field


class FacebookTokenRequest(BaseModel):
    """
    DTO cho request thêm tài khoản Facebook Page chỉ dựa trên User Token.
    Hệ thống sẽ tự động lấy User ID và Page ID đầu tiên.
    """
    user_access_token: str = Field(..., description="Facebook User Access Token của người dùng")
    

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
