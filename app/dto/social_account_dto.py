from typing import Optional
from pydantic import BaseModel, Field


class FacebookTokenRequest(BaseModel):
    """
    DTO cho request cung cấp Facebook Page Access Token.
    """
    access_token: str = Field(..., description="Facebook Page Access Token")
    page_id: str = Field(..., description="ID của Facebook Page")
    

class SocialAccountResponse(BaseModel):
    """
    DTO cho response trả về thông tin tài khoản mạng xã hội.
    """
    id: str
    platform: str
    account_name: str
    account_id: str
    is_active: bool
    created_at: str
    
    class Config:
        from_attributes = True
