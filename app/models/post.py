# from datetime import datetime
# from typing import List
# from uuid import UUID, uuid4

# from sqlalchemy import Column, String, Text, DateTime, ForeignKey
# from sqlalchemy.dialects.postgresql import UUID as PGUUID
# from sqlalchemy.orm import relationship

# from app.database.database import Base


# class Post(Base):
#     """
#     Model cho bảng posts trong database.
#     Lưu trữ thông tin các bài đăng chính, có thể đăng lên nhiều nền tảng.
#     """
#     __tablename__ = "posts"
    
#     id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)
#     user_id = Column(PGUUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    
#     # Content fields
#     prompt_for_content = Column(Text, nullable=True)
#     generated_content = Column(Text, nullable=True)
#     final_content = Column(Text, nullable=True)
    
#     # Brand and platform
#     brand_name = Column(String, nullable=True)
    
#     # Timestamps
#     created_at = Column(DateTime, default=datetime.utcnow)
#     updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
#     # Relationships
#     user = relationship("User", back_populates="posts")
#     platform_posts = relationship("PlatformPost", back_populates="post")
#     # Link to media assets (many-to-many)
#     media_assets = relationship(
#         "MediaAsset",
#         secondary="post_media",
#         back_populates="posts",
#     )