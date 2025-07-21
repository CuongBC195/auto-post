import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database.database import Base

class Brand(Base):
    """
    Model cho bảng thương hiệu, liên kết với dịch vụ.
    """
    __tablename__ = "brands"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String, nullable=False, index=True)  # Tên thương hiệu (vd: Pisen, Pin Zin)
    warranty = Column(String, nullable=False)  # Bảo hành (vd: 12 tháng, 24 tháng)
    service_id = Column(UUID(as_uuid=True), ForeignKey("services.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    service = relationship("Service", back_populates="brands") 