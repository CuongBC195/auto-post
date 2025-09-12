import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from app.utils.time import get_vn_now
from app.database.database import Base

class Service(Base):
    """
    Model cho bảng dịch vụ, liên kết với người dùng.
    """
    __tablename__ = "services"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False, index=True)  # Tên dịch vụ (vd: Thay pin)
    conditions = Column(ARRAY(String), nullable=True) # Điều kiện thường
    applied_conditions = Column(ARRAY(String), nullable=True) # Điều kiện đã áp dụng (cố định)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_vn_now)
    updated_at = Column(DateTime(timezone=True), default=get_vn_now, onupdate=get_vn_now)
    trashed_at = Column(DateTime(timezone=True), nullable=True)  # Thời gian xóa mềm
    purge_after = Column(DateTime(timezone=True), nullable=True)  # Thời gian xóa vĩnh viễn (1 ngày sau trashed_at)

    # Relationships
    user = relationship("User", backref="services")
    brands = relationship("Brand", back_populates="service", cascade="all, delete-orphan")
