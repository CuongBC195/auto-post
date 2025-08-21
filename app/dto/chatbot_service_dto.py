import uuid
from pydantic import BaseModel
from typing import Optional

class ChatbotServiceBase(BaseModel):
    name: str
    description: Optional[str] = None
    base_price: int

class ChatbotServiceCreate(ChatbotServiceBase):
    pass

class ChatbotServiceUpdate(ChatbotServiceBase):
    pass

class ChatbotServiceRead(ChatbotServiceBase):
    id: uuid.UUID

    class Config:
        from_attributes = True 