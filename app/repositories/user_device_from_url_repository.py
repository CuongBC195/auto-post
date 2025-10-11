from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from typing import Optional
import uuid

from app.models.user_device_from_url import UserDeviceFromUrl


class UserDeviceFromUrlRepository:
    @staticmethod
    async def create(db: AsyncSession, data: dict) -> UserDeviceFromUrl:
        obj = UserDeviceFromUrl(**data)
        db.add(obj)
        await db.commit()
        # Return with relationships
        result = await db.execute(
            select(UserDeviceFromUrl)
            .options(
                joinedload(UserDeviceFromUrl.device_info),
                joinedload(UserDeviceFromUrl.color),
                joinedload(UserDeviceFromUrl.device_storage),
            )
            .where(UserDeviceFromUrl.id == obj.id)
        )
        return result.scalars().first()

    @staticmethod
    async def get_by_product_code_and_user_id(db: AsyncSession, product_code: str, user_id: uuid.UUID) -> Optional[UserDeviceFromUrl]:
        if not product_code:
            return None
        result = await db.execute(
            select(UserDeviceFromUrl)
            .where(UserDeviceFromUrl.product_code == product_code)
            .where(UserDeviceFromUrl.user_id == user_id)
        )
        return result.scalars().first()

    @staticmethod
    async def update(db: AsyncSession, entity_id: uuid.UUID, data: dict) -> Optional[UserDeviceFromUrl]:
        result = await db.execute(select(UserDeviceFromUrl).where(UserDeviceFromUrl.id == entity_id))
        obj = result.scalars().first()
        if not obj:
            return None
        update_data = {k: v for k, v in data.items() if v is not None}
        for key, value in update_data.items():
            setattr(obj, key, value)
        await db.commit()
        # Reload with relationships
        result = await db.execute(
            select(UserDeviceFromUrl)
            .options(
                joinedload(UserDeviceFromUrl.device_info),
                joinedload(UserDeviceFromUrl.color),
                joinedload(UserDeviceFromUrl.device_storage),
            )
            .where(UserDeviceFromUrl.id == entity_id)
        )
        return result.scalars().first()

    @staticmethod
    async def get_by_id_with_details(db: AsyncSession, entity_id: uuid.UUID) -> Optional[UserDeviceFromUrl]:
        result = await db.execute(
            select(UserDeviceFromUrl)
            .options(
                joinedload(UserDeviceFromUrl.device_info),
                joinedload(UserDeviceFromUrl.color),
                joinedload(UserDeviceFromUrl.device_storage),
            )
            .where(UserDeviceFromUrl.id == entity_id)
        )
        return result.scalars().first()
