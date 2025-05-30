import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database.database import Base


class MediaAsset(Base):
    """
    Model cho bảng media_assets trong database.
    Lưu trữ thông tin media (hình ảnh, video) được tải lên.
    """
    __tablename__ = "media_assets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    file_name = Column(String, nullable=False)
    file_type = Column(String, nullable=False)  # 'image/jpeg', 'video/mp4', etc.
    storage_path = Column(String, nullable=False)  # đường dẫn trên cloud storage
    url = Column(String, nullable=True)  # URL công khai để truy cập tài nguyên
    duration = Column(Integer, nullable=True)  # Thời lượng video (giây)
    uploaded_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="media_assets")
    posts = relationship("Post", secondary="post_media", back_populates="media_assets")
