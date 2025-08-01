from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, asc, desc
from sqlalchemy.orm import selectinload
from typing import Optional, List
import uuid

from app.models.brand import Brand
from app.dto.brand_dto import BrandCreate, BrandUpdate

class BrandRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    async def get_last_service_code(db: AsyncSession) -> Optional[str]:
        query = select(Brand.service_code).order_by(Brand.created_at.desc()).limit(1)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_service_code(db: AsyncSession, service_code: str) -> Optional[Brand]:
        query = select(Brand).where(Brand.service_code == service_code)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def create(db: AsyncSession, brand: Brand) -> Brand:
        last_code = await BrandRepository.get_last_service_code(db)
        if last_code:
            last_number = int(last_code.replace("dv", ""))
            new_number = last_number + 1
            brand.service_code = f"dv{new_number:05d}"
        else:
            brand.service_code = "dv00001"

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
    async def get_by_id_with_details(db: AsyncSession, brand_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).options(selectinload(Brand.service)).where(Brand.id == brand_id)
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
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None, sort_by: Optional[str] = None, sort_order: Optional[str] = 'asc') -> List[Brand]:
        query = select(Brand).options(selectinload(Brand.service))
        
        if service_id:
            query = query.where(Brand.service_id == service_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Brand.name.ilike(search_term))
        
        if sort_by:
            column = getattr(Brand, sort_by, None)
            if column:
                if sort_order == 'desc':
                    query = query.order_by(desc(column))
                else:
                    query = query.order_by(asc(column))
            else:
                # Default sort if column not found
                query = query.order_by(Brand.created_at.desc())
        else:
            query = query.order_by(Brand.created_at.desc())
            
        query = query.offset(skip).limit(limit)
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