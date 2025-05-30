import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database.database import Base


class Post(Base):
    """
    Model cho bảng posts trong database.
    Lưu trữ thông tin các bài đăng chính, có thể đăng lên nhiều nền tảng.
    """
    __tablename__ = "posts"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, nullable=True)  # Tiêu đề, chủ yếu cho YouTube
    content = Column(Text, nullable=True)  # Nội dung bài đăng
    brand = Column(String, nullable=True)  # Thương hiệu liên quan
    scheduled_time = Column(DateTime, nullable=True)  # Thời gian lên lịch đăng
    is_content_generated = Column(Boolean, default=False)  # Đánh dấu nội dung được tạo tự động
    generation_prompt = Column(Text, nullable=True)  # Prompt dùng để tạo nội dung
    background_image_id = Column(UUID(as_uuid=True), ForeignKey("media_assets.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="posts")
    media_assets = relationship("MediaAsset", secondary="post_media", back_populates="posts")
    platform_posts = relationship("PlatformPost", back_populates="post")
    background_image = relationship("MediaAsset", foreign_keys=[background_image_id])
