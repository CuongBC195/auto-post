from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, exists, and_, or_
from sqlalchemy.orm import selectinload
from typing import Optional, List
import uuid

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
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 1000, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[Service]:
        return await ServiceRepository.get_all_with_product_count(db, skip, limit, search, user_id)

    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> int:
        query = select(func.count()).select_from(Service)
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
                                Brand.device_type.ilike(search_term)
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
        product_count_subquery = (
            select(Brand.service_id, func.count(Brand.id).label("product_count"))
            .group_by(Brand.service_id)
            .subquery()
        )

        query = (
            select(Service, func.coalesce(product_count_subquery.c.product_count, 0))
            .outerjoin(product_count_subquery, Service.id == product_count_subquery.c.service_id)
        )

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
                                Brand.device_type.ilike(search_term)
                            )
                        )
                    )
                )
            )

        query = query.order_by(Service.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        
        services_with_count = result.all()
        
        services = []
        for service, count in services_with_count:
            service.product_count = count
            services.append(service)
            
        return services