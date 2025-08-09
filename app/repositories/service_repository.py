from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional, List
import uuid

from app.models.service import Service
from app.dto.service_dto import ServiceUpdate

class ServiceRepository:
    @staticmethod
    async def create(db: AsyncSession, service: Service) -> Service:
        db.add(service)
        await db.commit()
        await db.refresh(service)
        return service

    @staticmethod
    async def get_by_id(db: AsyncSession, service_id: uuid.UUID) -> Optional[Service]:
        query = select(Service).where(Service.id == service_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_name(db: AsyncSession, name: str, user_id: uuid.UUID) -> Optional[Service]:
        query = select(Service).where(
            func.lower(func.trim(Service.name)) == name.lower().strip(), 
            Service.user_id == user_id
        )
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def update(db: AsyncSession, service_id: uuid.UUID, data: ServiceUpdate) -> Optional[Service]:
        db_service = await ServiceRepository.get_by_id(db, service_id)
        if not db_service:
            return None
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_service, key, value)
        await db.commit()
        await db.refresh(db_service)
        return db_service

    @staticmethod
    async def delete(db: AsyncSession, service_id: uuid.UUID) -> bool:
        db_service = await ServiceRepository.get_by_id(db, service_id)
        if not db_service:
            return False
        await db.delete(db_service)
        await db.commit()
        return True

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[Service]:
        query = select(Service)
        if user_id:
            query = query.where(Service.user_id == user_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Service.name.ilike(search_term))
        query = query.order_by(Service.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> int:
        query = select(func.count()).select_from(Service)
        if user_id:
            query = query.where(Service.user_id == user_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Service.name.ilike(search_term))
        result = await db.execute(query)
        return result.scalar_one()