from sqlalchemy import Column, String, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
from app.database.database import Base
import uuid

class ScheduledVideo(Base):
    __tablename__ = "scheduled_videos"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    account_id = Column(UUID(as_uuid=True), ForeignKey("social_accounts.id"), nullable=False)
    
    # Video information
    title = Column(String, nullable=False)
    description = Column(Text)
    tags = Column(String)  # Store as comma-separated string
    privacy_status = Column(String, default="private")
    
    # Video file information
    video_url = Column(String, nullable=False)  # URL from Supabase
    video_filename = Column(String, nullable=False)
    
    # Schedule information
    scheduled_time = Column(DateTime, nullable=False)
    status = Column(String, default="pending")  # pending, processing, completed, failed
    
    # YouTube information (after upload)
    youtube_video_id = Column(String)
    youtube_url = Column(String)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow) 