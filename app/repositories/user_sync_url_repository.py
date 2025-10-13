from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
import uuid
from typing import Optional

from app.models.user_sync_url import UserSyncUrl


class UserSyncUrlRepository:
    @staticmethod
    async def upsert(db: AsyncSession, user_id: uuid.UUID, url: str, is_active: bool = True, type_url: Optional[str] = None, url_today: Optional[str] = None) -> UserSyncUrl:
        result = await db.execute(select(UserSyncUrl).filter(UserSyncUrl.user_id == user_id))
        record = result.scalars().first()
        if record:
            record.url = url
            record.is_active = is_active
            if type_url is not None:
                record.type_url = type_url
            if url_today is not None:
                record.url_today = url_today
        else:
            record = UserSyncUrl(user_id=user_id, url=url, is_active=is_active, type_url=type_url, url_today=url_today)
            db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID, only_active: bool = True) -> Optional[UserSyncUrl]:
        query = select(UserSyncUrl).filter(UserSyncUrl.user_id == user_id)
        if only_active:
            query = query.filter(UserSyncUrl.is_active == True)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def update(db: AsyncSession, user_id: uuid.UUID, url: Optional[str] = None, is_active: Optional[bool] = None, type_url: Optional[str] = None, url_today: Optional[str] = None) -> Optional[UserSyncUrl]:
        result = await db.execute(select(UserSyncUrl).filter(UserSyncUrl.user_id == user_id))
        record = result.scalars().first()
        if not record:
            return None
        if url is not None:
            record.url = url
        if is_active is not None:
            record.is_active = is_active
        if type_url is not None:
            record.type_url = type_url
        if url_today is not None:
            record.url_today = url_today
        await db.commit()
        await db.refresh(record)
        return record

    @staticmethod
    async def deactivate(db: AsyncSession, user_id: uuid.UUID) -> bool:
        result = await db.execute(select(UserSyncUrl).filter(UserSyncUrl.user_id == user_id))
        record = result.scalars().first()
        if not record:
            return False
        record.is_active = False
        await db.commit()
        return True
