import uuid
from pydantic import BaseModel
from typing import Optional, List
from .chatbot_service_dto import ChatbotServiceRead

class ChatbotPlanBase(BaseModel):
    name: str
    description: Optional[str] = None
    monthly_price: int

class ChatbotPlanCreate(ChatbotPlanBase):
    service_ids: List[uuid.UUID]

class ChatbotPlanUpdate(ChatbotPlanBase):
    service_ids: Optional[List[uuid.UUID]] = None

class ChatbotPlanRead(ChatbotPlanBase):
    id: uuid.UUID
    services: List[ChatbotServiceRead] = []

    class Config:
        from_attributes = True 