from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, asc, desc
from sqlalchemy.orm import selectinload
from typing import Optional, List
import uuid

from app.models.device_brand import DeviceBrand
from app.dto.device_brand_dto import DeviceBrandCreate, DeviceBrandUpdate

class DeviceBrandRepository:
    @staticmethod
    async def create(db: AsyncSession, device_brand: DeviceBrand) -> DeviceBrand:
        db.add(device_brand)
        await db.commit()
        await db.refresh(device_brand)
        return device_brand

    @staticmethod
    async def get_by_id(db: AsyncSession, device_brand_id: uuid.UUID) -> Optional[DeviceBrand]:
        query = select(DeviceBrand).where(DeviceBrand.id == device_brand_id)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_name_and_user(db: AsyncSession, name: str, user_id: uuid.UUID) -> Optional[DeviceBrand]:
        query = select(DeviceBrand).where(
            DeviceBrand.name == name,
            DeviceBrand.user_id == user_id
        )
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_name(db: AsyncSession, name: str) -> Optional[DeviceBrand]:
        query = select(DeviceBrand).where(DeviceBrand.name == name)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_all_by_user(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: Optional[str] = None) -> List[DeviceBrand]:
        query = select(DeviceBrand).where(DeviceBrand.user_id == user_id)
        
        if search:
            search_term = f"%{search}%"
            query = query.where(DeviceBrand.name.ilike(search_term))
        
        query = query.order_by(DeviceBrand.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def update(db: AsyncSession, device_brand_id: uuid.UUID, data: DeviceBrandUpdate) -> Optional[DeviceBrand]:
        db_device_brand = await DeviceBrandRepository.get_by_id(db, device_brand_id)
        if not db_device_brand:
            return None
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_device_brand, key, value)
        await db.commit()
        await db.refresh(db_device_brand)
        return db_device_brand

    @staticmethod
    async def delete(db: AsyncSession, device_brand_id: uuid.UUID) -> bool:
        db_device_brand = await DeviceBrandRepository.get_by_id(db, device_brand_id)
        if not db_device_brand:
            return False
        await db.delete(db_device_brand)
        await db.commit()
        return True
