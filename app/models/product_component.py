import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, ForeignKey, Numeric, DateTime
from sqlalchemy.dialects.postgresql import UUID as pgUUID
from sqlalchemy.orm import relationship
from app.database.database import Base

class ProductComponent(Base):
    __tablename__ = 'product_components'

    id = Column(pgUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    product_code = Column(String, unique=True, nullable=False, index=True)
    product_name = Column(String, nullable=False, index=True)
    amount = Column(Numeric(10, 2), nullable=False, default=0)
    trademark = Column(String, nullable=True)
    guarantee = Column(String, nullable=True) # Bảo hành
    stock = Column(Integer, nullable=False, default=0) # Tồn kho
    description = Column(Text, nullable=True)
    product_photo = Column(String, nullable=True)
    product_link = Column(String, nullable=True)
    
    # Foreign Keys
    user_id = Column(pgUUID(as_uuid=True), ForeignKey('users.id'), nullable=False)
    category_id = Column(pgUUID(as_uuid=True), ForeignKey('categories.id'), nullable=True)
    property_id = Column(pgUUID(as_uuid=True), ForeignKey('properties.id'), nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="product_components")
    category = relationship("Category", back_populates="product_components")
    property = relationship("Property", back_populates="product_components")

    def __repr__(self):
        return f"<ProductComponent(product_name='{self.product_name}', product_code='{self.product_code}')>" 