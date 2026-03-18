from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from pydantic import BaseModel
import uuid

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.repositories.ignored_conversation_repository import IgnoredConversationRepository
from app.logging.decorators import with_log_context

router = APIRouter()

# DTOs
class IgnoredConversationBase(BaseModel):
    platform: str
    platform_account_id: str
    thread_id: str
    name: Optional[str] = None

class IgnoredConversationCreate(IgnoredConversationBase):
    pass

class IgnoredConversationResponse(IgnoredConversationBase):
    id: uuid.UUID
    user_id: uuid.UUID

    class Config:
        from_attributes = True

@router.get("/ignored-conversations", response_model=List[IgnoredConversationResponse])
@with_log_context(
    event_action="ignored_conversations.list",
    event_category="ignored_conversations",
    source_layer="controller",
    source_controller="ignored_conversation_controller",
)
async def list_ignored(
    platform: Optional[str] = None,
    platform_account_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """List ignored conversations for the current user."""
    return await IgnoredConversationRepository.list(
        db, 
        user_id=current_user.id, 
        platform=platform, 
        platform_account_id=platform_account_id, 
        limit=limit, 
        offset=offset
    )

@router.post("/ignored-conversations", response_model=IgnoredConversationResponse, status_code=status.HTTP_201_CREATED)
@with_log_context(
    event_action="ignored_conversations.upsert",
    event_category="ignored_conversations",
    source_layer="controller",
    source_controller="ignored_conversation_controller",
)
async def upsert_ignored(
    item: IgnoredConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Add or update an ignored conversation."""
    if not item.platform or not item.platform_account_id or not item.thread_id:
        raise HTTPException(status_code=400, detail="Missing required fields")

    return await IgnoredConversationRepository.upsert(
        db,
        user_id=current_user.id,
        platform=item.platform,
        platform_account_id=item.platform_account_id,
        thread_id=item.thread_id,
        name=item.name
    )

@router.delete("/ignored-conversations/{id}")
@with_log_context(
    event_action="ignored_conversations.delete",
    event_category="ignored_conversations",
    source_layer="controller",
    source_controller="ignored_conversation_controller",
)
async def delete_ignored(
    id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Remove an ignored conversation."""
    success = await IgnoredConversationRepository.delete(db, id=id, user_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}
