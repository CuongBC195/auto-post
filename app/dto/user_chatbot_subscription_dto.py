import uuid
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional
from .chatbot_plan_dto import ChatbotPlanRead

class UserChatbotSubscriptionCreate(BaseModel):
    plan_id: uuid.UUID
    months_subscribed: int = Field(..., gt=0, description="Số tháng đăng ký, phải lớn hơn 0")

class UserChatbotSubscriptionRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    plan: ChatbotPlanRead
    start_date: datetime
    end_date: datetime
    months_subscribed: int
    total_price: int
    is_active: bool

    class Config:
        from_attributes = True 