from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.database.database import get_db
from app.models.user import User
from app.dto.device_storage_dto import DeviceStorageCreate, DeviceStorageUpdate, DeviceStorageResponse
from app.services.device_info_service import DeviceInfoService
from app.middlewares.auth_middleware import get_current_user, get_current_active_superuser


router = APIRouter(prefix="/device-storages")


@router.post("", response_model=DeviceStorageResponse, status_code=status.HTTP_201_CREATED)
async def create_device_storage(
    device_info_id: uuid.UUID,
    capacity: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser)
):
    """
    Thêm một tùy chọn dung lượng cho thiết bị.
    Chỉ admin mới có quyền thực hiện.
    """
    try:
        device_storage = await DeviceInfoService.add_storage_to_device(db, device_info_id, capacity)
        return device_storage
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{storage_id}", status_code=status.HTTP_200_OK)
async def delete_device_storage(
    storage_id: uuid.UUID,
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser)
):
    """
    Xóa một tùy chọn dung lượng khỏi thiết bị.
    Chỉ admin mới có quyền thực hiện.
    """
    try:
        success = await DeviceInfoService.remove_storage_from_device(db, device_info_id, storage_id)
        if success:
            return {"message": "Đã xóa dung lượng thành công"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Không thể xóa dung lượng"
            )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/by-device/{device_info_id}", response_model=List[DeviceStorageResponse])
async def get_device_storages(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách dung lượng của một thiết bị.
    """
    try:
        device_storages = await DeviceInfoService.get_device_storages(db, device_info_id)
        return device_storages
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )