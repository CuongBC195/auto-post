from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.dto.user_sync_url_dto import UserSyncUrlCreate, UserSyncUrlUpdate, UserSyncUrlRead
from app.repositories.user_sync_url_repository import UserSyncUrlRepository

router = APIRouter()

@router.get("/sync-url", response_model=Optional[UserSyncUrlRead])
async def get_sync_url(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    record = await UserSyncUrlRepository.get_by_user_id(db, current_user.id, only_active=False)
    if not record:
        return None
    return UserSyncUrlRead(user_id=record.user_id, url=record.url, is_active=record.is_active)

@router.post("/sync-url", response_model=UserSyncUrlRead, status_code=status.HTTP_201_CREATED)
async def upsert_sync_url(
    payload: UserSyncUrlCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not payload.url:
        raise HTTPException(status_code=400, detail="URL không được để trống")
    record = await UserSyncUrlRepository.upsert(db, current_user.id, payload.url, payload.is_active)
    return UserSyncUrlRead(user_id=record.user_id, url=record.url, is_active=record.is_active)

@router.put("/sync-url", response_model=UserSyncUrlRead)
async def update_sync_url(
    payload: UserSyncUrlUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    record = await UserSyncUrlRepository.update(db, current_user.id, url=payload.url, is_active=payload.is_active)
    if not record:
        raise HTTPException(status_code=404, detail="Chưa có sync URL để cập nhật")
    return UserSyncUrlRead(user_id=record.user_id, url=record.url, is_active=record.is_active)

@router.delete("/sync-url", response_model=dict)
async def deactivate_sync_url(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    ok = await UserSyncUrlRepository.deactivate(db, current_user.id)
    if not ok:
        raise HTTPException(status_code=404, detail="Không tìm thấy sync URL để vô hiệu hoá")
    return {"success": True}
