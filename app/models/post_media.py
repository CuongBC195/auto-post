# from datetime import datetime
# from sqlalchemy import Column, String, DateTime, ForeignKey
# from sqlalchemy.dialects.postgresql import UUID

# from app.database.database import Base


# class PostMedia(Base):
#     """
#     Model cho bảng post_media trong database.
#     Liên kết nhiều-nhiều giữa bài đăng và media assets.
#     """
#     __tablename__ = "post_media"
    
#     post_id = Column(UUID(as_uuid=True), ForeignKey("posts.id", ondelete="CASCADE"), primary_key=True)
#     media_id = Column(UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="CASCADE"), primary_key=True)
#     media_type = Column(String, nullable=False)  # 'image', 'video', 'thumbnail'
#     created_at = Column(DateTime, default=datetime.utcnow)
