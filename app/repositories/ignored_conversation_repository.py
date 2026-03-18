from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from sqlalchemy.dialects.postgresql import insert
from typing import Optional, List
import uuid

from app.models.ignored_conversation import IgnoredConversation


class IgnoredConversationRepository:
    @staticmethod
    async def list(
        db: AsyncSession,
        user_id: uuid.UUID | str,
        platform: Optional[str] = None,
        platform_account_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0
    ) -> List[IgnoredConversation]:
        stmt = select(IgnoredConversation).where(IgnoredConversation.user_id == user_id)
        if platform:
            stmt = stmt.where(IgnoredConversation.platform == platform)
        if platform_account_id:
            stmt = stmt.where(IgnoredConversation.platform_account_id == platform_account_id)
        
        stmt = stmt.order_by(IgnoredConversation.updated_at.desc()).limit(limit).offset(offset)
        result = await db.execute(stmt)
        return result.scalars().all()

    @staticmethod
    async def get_by_id(db: AsyncSession, id: uuid.UUID | str) -> Optional[IgnoredConversation]:
        stmt = select(IgnoredConversation).where(IgnoredConversation.id == id)
        result = await db.execute(stmt)
        return result.scalars().first()

    @staticmethod
    async def is_ignored(
        db: AsyncSession,
        user_id: uuid.UUID | str,
        platform: str,
        platform_account_id: str,
        thread_id: str
    ) -> bool:
        """Check if a specific conversation is ignored."""
        stmt = select(IgnoredConversation).where(
            IgnoredConversation.user_id == user_id,
            IgnoredConversation.platform == platform,
            IgnoredConversation.platform_account_id == platform_account_id,
            IgnoredConversation.thread_id == thread_id
        )
        result = await db.execute(stmt)
        return result.scalars().first() is not None

    @staticmethod
    async def upsert(
        db: AsyncSession,
        user_id: uuid.UUID,
        platform: str,
        platform_account_id: str,
        thread_id: str,
        name: Optional[str] = None
    ) -> IgnoredConversation:
        """
        Upsert an ignored conversation.
        Uses PostgreSQL ON CONFLICT DO UPDATE.
        """
        stmt = insert(IgnoredConversation).values(
            user_id=user_id,
            platform=platform,
            platform_account_id=platform_account_id,
            thread_id=thread_id,
            name=name
        ).on_conflict_do_update(
            index_elements=["platform", "platform_account_id", "thread_id"],
            set_={
                "name": name,
                "user_id": user_id,  # Ensure ownership correctness if collision happens
                "updated_at": IgnoredConversation.updated_at.default.arg  # Force update timestamp
            }
        ).returning(IgnoredConversation)
        
        result = await db.execute(stmt)
        await db.commit()
        return result.scalars().first()

    @staticmethod
    async def delete(db: AsyncSession, id: uuid.UUID | str, user_id: uuid.UUID | str) -> bool:
        stmt = delete(IgnoredConversation).where(
            IgnoredConversation.id == id,
            IgnoredConversation.user_id == user_id
        )
        result = await db.execute(stmt)
        await db.commit()
        return result.rowcount > 0
