from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship

from app.database.database import Base


class YouTubeMetadata(Base):
    """
    Model cho bảng youtube_metadata trong database.
    Lưu trữ thông tin đặc thù cho bài đăng YouTube.
    """
    __tablename__ = "youtube_metadata"
    
    platform_post_id = Column(UUID(as_uuid=True), ForeignKey("platform_posts.id", ondelete="CASCADE"), primary_key=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    tags = Column(ARRAY(String), nullable=True)
    category_id = Column(String, nullable=True)
    privacy_status = Column(String, default="public")  # 'public', 'private', 'unlisted'
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    platform_post = relationship("PlatformPost", back_populates="youtube_metadata")
