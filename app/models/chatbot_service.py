import uuid
from sqlalchemy import Column, String, Text, Integer
from sqlalchemy.dialects.postgresql import UUID
from app.database.database import Base

class ChatbotService(Base):
    __tablename__ = 'chatbot_services'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False, unique=True, index=True)
    description = Column(Text, nullable=True)
    base_price = Column(Integer, nullable=False)  # Giá cơ bản hàng tháng

    def __repr__(self):
        return f"<ChatbotService(name='{self.name}')>" 