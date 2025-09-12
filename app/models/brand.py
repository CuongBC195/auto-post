import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from app.database.database import Base
from app.utils.time import get_vn_now

class Brand(Base):
    """
    Model cho bảng thương hiệu, liên kết với dịch vụ.
    """
    __tablename__ = "brands"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_code = Column(String, nullable=False, unique=True, index=True) # Mã dịch vụ
    name = Column(String, nullable=False, index=True)  # Tên thương hiệu (vd: Pisen, Pin Zin)
    warranty = Column(String, nullable=False)  # Bảo hành (vd: 12 tháng, 24 tháng)
    note = Column(String, nullable=True) # Ghi chú
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id"), nullable=False)
    device_brand_id = Column(UUID(as_uuid=True), ForeignKey("device_brands.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_vn_now)
    updated_at = Column(DateTime(timezone=True), default=get_vn_now, onupdate=get_vn_now)
    trashed_at = Column(DateTime(timezone=True), nullable=True)  # Thời gian xóa mềm
    purge_after = Column(DateTime(timezone=True), nullable=True)  # Thời gian xóa vĩnh viễn (1 ngày sau trashed_at)
    price = Column(String, nullable=True)  # Giá bán lẻ của máy
    wholesale_price = Column(String, nullable=True)  # Giá bán buôn của máy
    device_type = Column(String, nullable=True)  # Tên loại máy
    color = Column(String, nullable=True)  # Màu sắc của máy

    # Relationships
    service = relationship("Service", back_populates="brands")
    device_brand = relationship("DeviceBrand", back_populates="brands")