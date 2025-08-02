from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid

from app.models.device_brand import DeviceBrand
from app.dto.device_brand_dto import DeviceBrandCreate, DeviceBrandUpdate
from app.repositories.device_brand_repository import DeviceBrandRepository

class DeviceBrandService:
    @staticmethod
    async def create_device_brand(db: AsyncSession, data: DeviceBrandCreate) -> DeviceBrand:
        # Check if device brand already exists for this user
        existing = await DeviceBrandRepository.get_by_name_and_user(db, data.name, data.user_id)
        if existing:
            return existing
            
        device_brand = DeviceBrand(
            name=data.name,
            user_id=data.user_id
        )
        return await DeviceBrandRepository.create(db, device_brand)

    @staticmethod
    async def get_device_brand(db: AsyncSession, device_brand_id: uuid.UUID) -> DeviceBrand:
        device_brand = await DeviceBrandRepository.get_by_id(db, device_brand_id)
        if not device_brand:
            raise Exception("Không tìm thấy hãng điện thoại")
        return device_brand

    @staticmethod
    async def get_all_device_brands(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: Optional[str] = None) -> List[DeviceBrand]:
        return await DeviceBrandRepository.get_all_by_user(db, user_id, skip, limit, search)

    @staticmethod
    async def update_device_brand(db: AsyncSession, device_brand_id: uuid.UUID, data: DeviceBrandUpdate) -> DeviceBrand:
        device_brand = await DeviceBrandRepository.update(db, device_brand_id, data)
        if not device_brand:
            raise Exception("Không tìm thấy hãng điện thoại để cập nhật")
        return device_brand

    @staticmethod
    async def delete_device_brand(db: AsyncSession, device_brand_id: uuid.UUID) -> bool:
        deleted = await DeviceBrandRepository.delete(db, device_brand_id)
        if not deleted:
            raise Exception("Không tìm thấy hãng điện thoại để xóa")
        return deleted
