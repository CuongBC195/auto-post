from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.database.database import Base

class UserZaloSession(Base):
    __tablename__ = "user_zalo_sessions"

    id = Column(Integer, primary_key=True, index=True)
    # User ID hệ thống (Người đang login)
    user_id = Column(String, index=True, nullable=False) 
    
    # Zalo UID (Quan trọng: unique=True để chặn trùng từ cấp độ DB)
    zalo_id = Column(String, unique=True, index=True, nullable=False)
    
    display_name = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())