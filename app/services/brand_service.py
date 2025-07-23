from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid

from app.models.brand import Brand
from app.dto.brand_dto import BrandCreate, BrandUpdate
from app.repositories.brand_repository import BrandRepository

class BrandService:
    @staticmethod
    async def create_brand(db: AsyncSession, data: BrandCreate) -> Brand:
        existing = await BrandRepository.get_by_name(db, data.name, data.service_id)
        if existing:
            raise Exception(f"Thương hiệu '{data.name}' đã tồn tại cho dịch vụ này")
        brand = Brand(
            name=data.name,
            warranty=data.warranty,
            service_id=data.service_id,
            device_type=data.device_type,
            color=data.color,
            price=data.price
        )
        return await BrandRepository.create(db, brand)

    @staticmethod
    async def get_brand(db: AsyncSession, brand_id: uuid.UUID) -> Brand:
        brand = await BrandRepository.get_by_id(db, brand_id)
        if not brand:
            raise Exception("Không tìm thấy thương hiệu")
        return brand

    @staticmethod
    async def update_brand(db: AsyncSession, brand_id: uuid.UUID, data: BrandUpdate) -> Brand:
        brand = await BrandRepository.get_by_id(db, brand_id)
        if not brand:
            raise Exception("Không tìm thấy thương hiệu")
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(brand, key, value)
        
        await db.commit()
        await db.refresh(brand)
        return brand

    @staticmethod
    async def delete_brand(db: AsyncSession, brand_id: uuid.UUID) -> bool:
        deleted = await BrandRepository.delete(db, brand_id)
        if not deleted:
            raise Exception("Không tìm thấy thương hiệu để xóa")
        return deleted

    @staticmethod
    async def get_all_brands(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None) -> List[Brand]:
        return await BrandRepository.get_all(db, skip, limit, search, service_id)

    @staticmethod
    async def count_brands(db: AsyncSession, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None) -> int:
        return await BrandRepository.count_all(db, search, service_id) 