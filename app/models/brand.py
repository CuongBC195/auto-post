import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database.database import Base

class Brand(Base):
    """
    Model cho bảng thương hiệu, liên kết với dịch vụ.
    """
    __tablename__ = "brands"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    service_code = Column(String, nullable=False, unique=True, index=True) # Mã dịch vụ
    name = Column(String, nullable=False, index=True)  # Tên thương hiệu (vd: Pisen, Pin Zin)
    device_brand = Column(String, index=True) # Hãng điện thoại (vd: Apple, Samsung)
    warranty = Column(String, nullable=False)  # Bảo hành (vd: 12 tháng, 24 tháng)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    price = Column(String, nullable=True)  # Giá của máy
    device_type = Column(String, nullable=True)  # Tên loại máy
    color = Column(String, nullable=True)  # Màu sắc của máy

    # Relationships
    service = relationship("Service", back_populates="brands") 
