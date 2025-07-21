from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import uuid

from app.models.brand import Brand
from app.dto.brand_dto import BrandUpdate

class BrandRepository:
    @staticmethod
    async def create(db: AsyncSession, brand: Brand) -> Brand:
        db.add(brand)
        await db.commit()
        await db.refresh(brand)
        return brand

    @staticmethod
    async def get_by_id(db: AsyncSession, brand_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).where(Brand.id == brand_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_name(db: AsyncSession, name: str, service_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).where(Brand.name == name, Brand.service_id == service_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def update(db: AsyncSession, brand_id: uuid.UUID, data: BrandUpdate) -> Optional[Brand]:
        db_brand = await BrandRepository.get_by_id(db, brand_id)
        if not db_brand:
            return None
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_brand, key, value)
        await db.commit()
        await db.refresh(db_brand)
        return db_brand

    @staticmethod
    async def delete(db: AsyncSession, brand_id: uuid.UUID) -> bool:
        db_brand = await BrandRepository.get_by_id(db, brand_id)
        if not db_brand:
            return False
        await db.delete(db_brand)
        await db.commit()
        return True

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None) -> List[Brand]:
        query = select(Brand)
        if service_id:
            query = query.where(Brand.service_id == service_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Brand.name.ilike(search_term))
        query = query.order_by(Brand.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None) -> int:
        from sqlalchemy import func
        query = select(func.count()).select_from(Brand)
        if service_id:
            query = query.where(Brand.service_id == service_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Brand.name.ilike(search_term))
        result = await db.execute(query)
        return result.scalar_one() 