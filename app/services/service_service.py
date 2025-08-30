from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid

from app.models.service import Service
from app.dto.service_dto import ServiceCreate, ServiceUpdate
from app.repositories.service_repository import ServiceRepository

class ServiceService:
    @staticmethod
    async def create_service(db: AsyncSession, data: ServiceCreate, user_id: uuid.UUID) -> Service:
        existing = await ServiceRepository.get_by_name(db, data.name, user_id)
        if existing:
            raise Exception(f"Dịch vụ '{data.name}' đã tồn tại")
        
        service_to_create = Service(
            name=data.name,
            conditions=data.conditions,
            user_id=user_id
        )

        return await ServiceRepository.create(db, service_to_create)

    @staticmethod
    async def get_service(db: AsyncSession, service_id: uuid.UUID) -> Service:
        service = await ServiceRepository.get_by_id(db, service_id)
        if not service:
            raise Exception("Không tìm thấy dịch vụ")
        return service

    @staticmethod
    async def update_service(db: AsyncSession, service_id: uuid.UUID, data: ServiceUpdate) -> Service:
        db_service = await ServiceRepository.get_by_id(db, service_id)
        if not db_service:
            raise Exception("Không tìm thấy dịch vụ để cập nhật")
        
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_service, key, value)
            
        await db.commit()
        await db.refresh(db_service)
        return db_service

    @staticmethod
    async def delete_service(db: AsyncSession, service_id: uuid.UUID) -> bool:
        deleted = await ServiceRepository.delete(db, service_id)
        if not deleted:
            raise Exception("Không tìm thấy dịch vụ để xóa")
        return deleted

    @staticmethod
    async def get_all_services(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[Service]:
        return await ServiceRepository.get_all(db, skip, limit, search, user_id)

    @staticmethod
    async def count_services(db: AsyncSession, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> int:
        return await ServiceRepository.count_all(db, search, user_id)

    @staticmethod
    async def bulk_delete_services(db: AsyncSession, service_ids: List[uuid.UUID]) -> dict:
        """
        Bulk delete multiple services
        Returns a dict with success count and any errors
        """
        results = {
            "success_count": 0,
            "error_count": 0,
            "errors": []
        }
        
        for service_id in service_ids:
            try:
                deleted = await ServiceRepository.delete(db, service_id)
                if deleted:
                    results["success_count"] += 1
                else:
                    results["error_count"] += 1
                    results["errors"].append(f"Không tìm thấy dịch vụ với ID: {service_id}")
            except Exception as e:
                results["error_count"] += 1
                results["errors"].append(f"Lỗi khi xóa dịch vụ {service_id}: {str(e)}")
        
        return results

    @staticmethod
    async def get_services_with_product_count(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> List[dict]:
        """
        Get services with product count for each service
        """
        return await ServiceRepository.get_all_with_product_count(db, skip, limit, search, user_id)