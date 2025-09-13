from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, exists, and_, or_
from sqlalchemy.orm import selectinload
from typing import Optional, List
import uuid
from datetime import date

from app.models.service import Service
from app.models.brand import Brand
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
        query = select(Service).where(Service.id == service_id, Service.trashed_at.is_(None))
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_name(db: AsyncSession, name: str, user_id: uuid.UUID) -> Optional[Service]:
        # Normalize by: collapse multiple spaces -> trim -> lower, on both sides
        normalized_db_name = func.lower(func.trim(func.regexp_replace(Service.name, r"\s+", " ", "g")))
        normalized_input_name = func.lower(func.trim(func.regexp_replace(name, r"\s+", " ", "g")))
        query = (
            select(Service)
            .where(
                normalized_db_name == normalized_input_name,
                Service.user_id == user_id,
                Service.trashed_at.is_(None)
            )
            .order_by(Service.created_at.desc())
            .limit(1)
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
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 1000, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[Service]:
        return await ServiceRepository.get_all_with_product_count(db, skip, limit, search, user_id)

    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> int:
        query = select(func.count()).select_from(Service).where(Service.trashed_at.is_(None))
        if user_id:
            query = query.where(Service.user_id == user_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    Service.name.ilike(search_term),
                    exists(
                        select(1).where(
                            and_(
                                Brand.service_id == Service.id,
                                Brand.device_type.ilike(search_term),
                                Brand.trashed_at.is_(None)
                            )
                        )
                    )
                )
            )
        result = await db.execute(query)
        return result.scalar_one()

    @staticmethod
    async def get_all_with_product_count(db: AsyncSession, skip: int = 0, limit: int = 1000, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[Service]:
        """
        Get all services with their product count using an efficient query.
        """
        # First, get the services
        query = select(Service).where(Service.trashed_at.is_(None))

        if user_id:
            query = query.where(Service.user_id == user_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    Service.name.ilike(search_term),
                    exists(
                        select(1).where(
                            and_(
                                Brand.service_id == Service.id,
                                Brand.device_type.ilike(search_term),
                                Brand.trashed_at.is_(None)
                            )
                        )
                    )
                )
            )

        query = query.order_by(Service.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        services = result.scalars().all()
        
        # Add product_count attribute to each service
        for service in services:
            count_query = select(func.count(Brand.id)).where(
                and_(
                    Brand.service_id == service.id,
                    Brand.trashed_at.is_(None)
                )
            )
            count_result = await db.execute(count_query)
            service.product_count = count_result.scalar_one()
        
        return services

    @staticmethod
    async def get_deleted_today_by_user_id(db: AsyncSession, user_id: uuid.UUID) -> List[Service]:
        """
        Lấy danh sách các services đã bị xóa mềm trong ngày hôm nay của user.
        """
        today = date.today()
        query = select(Service).where(
            and_(
                Service.user_id == user_id,
                Service.trashed_at.isnot(None),
                func.date(Service.trashed_at) == today
            )
        )
        result = await db.execute(query)
        return result.scalars().all()