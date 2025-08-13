from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid

from app.database.database import get_db
from app.dto.device_info_dto import DeviceInfoCreate, DeviceInfoUpdate, DeviceInfoRead
from app.services.device_info_service import DeviceInfoService
from app.dto.response import ResponseModel
from app.dto.color_dto import ColorRead
from app.dto.device_storage_dto import DeviceStorageResponse
from app.middlewares.auth_middleware import get_current_user, get_current_user_optional
from app.models.user import User
from app.exceptions.not_found_exception import NotFoundException

# Tạo router
router = APIRouter(prefix="/device-infos", tags=["Device Info"])


@router.post("", response_model=ResponseModel[DeviceInfoRead])
async def create_device_info(
    data: DeviceInfoCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tạo thông tin thiết bị mới.
    """
    # # Chỉ admin mới có quyền tạo thông tin thiết bị
    # if not current_user.is_admin:
    #     raise HTTPException(
    #         status_code=status.HTTP_403_FORBIDDEN,
    #         detail="Không có quyền thực hiện hành động này"
    #     )
    
    try:
        device_info = await DeviceInfoService.create_device_info(db, data, current_user)
        return ResponseModel.success(
            data=device_info,
            message="Tạo thông tin thiết bị thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/brands", response_model=ResponseModel[List[str]])
async def get_distinct_brands(
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy danh sách các thương hiệu duy nhất.
    """
    try:
        brands = await DeviceInfoService.get_all_brands(db)
        return ResponseModel.success(
            data=brands,
            message="Lấy danh sách thương hiệu thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{device_info_id}", response_model=ResponseModel[DeviceInfoRead])
async def get_device_info(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy thông tin thiết bị theo ID.
    """
    try:
        device_info = await DeviceInfoService.get_device_info(db, device_info_id)
        return ResponseModel.success(
            data=device_info,
            message="Lấy thông tin thiết bị thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("", response_model=ResponseModel[List[DeviceInfoRead]])
async def get_all_device_infos(
    skip: int = Query(0, ge=0),
    limit: int = Query(10, ge=1, le=100),
    search: Optional[str] = Query(None, description="Tìm kiếm theo tên model"),
    brand: Optional[str] = Query(None, description="Lọc theo tên thương hiệu"),
    sort_by: Optional[str] = Query(None, description="Trường để sắp xếp"),
    sort_order: Optional[str] = Query("desc", description="Thứ tự sắp xếp (asc hoặc desc)"),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """
    Lấy danh sách thông tin thiết bị với phân trang và tìm kiếm.
    """
    try:
        device_infos = await DeviceInfoService.get_all_device_infos(db, skip, limit, current_user, search, brand, sort_by, sort_order)
        # Đếm tổng số bản ghi để phân trang
        total_count = await DeviceInfoService.count_device_infos(db, current_user, search, brand)
        total_pages = max(1, (total_count + limit - 1) // limit)  # Ceiling division
        
        return ResponseModel.success(
            data=device_infos,
            message="Lấy danh sách thông tin thiết bị thành công",
            total=total_count,
            totalPages=total_pages
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/{device_info_id}", response_model=ResponseModel[DeviceInfoRead])
async def update_device_info(
    device_info_id: uuid.UUID,
    data: DeviceInfoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Cập nhật thông tin thiết bị.
    """
    try:
        device_info = await DeviceInfoService.update_device_info(db, device_info_id, data, current_user)
        return ResponseModel.success(
            data=device_info,
            message="Cập nhật thông tin thiết bị thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{device_info_id}", response_model=ResponseModel[bool])
async def delete_device_info(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa thông tin thiết bị.
    """
    # Chỉ admin mới có quyền xóa thông tin thiết bị
    try:
        result = await DeviceInfoService.delete_device_info(db, device_info_id, current_user)
        if not result:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền xóa mục này hoặc mục không tồn tại."
            )
        return ResponseModel.success(
            data=result,
            message="Xóa thông tin thiết bị thành công"
        )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("/{device_info_id}/colors/{color_id}", response_model=ResponseModel[bool])
async def add_color_to_device(
    device_info_id: uuid.UUID,
    color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Thêm một màu sắc cho thiết bị.
    """
    try:
        result = await DeviceInfoService.add_color_to_device(db, device_info_id, color_id, current_user)
        return ResponseModel(
            data=result,
            message="Thêm màu sắc cho thiết bị thành công"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi: {str(e)}"
        )


@router.delete("/{device_info_id}/colors/{color_id}", response_model=ResponseModel[bool])
async def remove_color_from_device(
    device_info_id: uuid.UUID,
    color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa một màu sắc khỏi thiết bị.
    """
    try:
        result = await DeviceInfoService.remove_color_from_device(db, device_info_id, color_id, current_user)
        if not result:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bạn không có quyền xóa màu khỏi thiết bị này."
            )
        return ResponseModel.success(
            data=result,
            message="Xóa màu sắc khỏi thiết bị thành công"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi: {str(e)}"
        )


@router.get("/{device_info_id}/colors", response_model=ResponseModel[List[ColorRead]])
async def get_device_colors(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách màu sắc của một thiết bị.
    """
    try:
        colors = await DeviceInfoService.get_device_colors(db, device_info_id, current_user)
        return ResponseModel(
            data=colors,
            message="Lấy danh sách màu sắc của thiết bị thành công"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi: {str(e)}"
        )


@router.get("/{device_info_id}/storages", response_model=ResponseModel[List[DeviceStorageResponse]])
async def get_device_storages(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách dung lượng của một thiết bị.
    """
    try:
        storages = await DeviceInfoService.get_device_storages(db, device_info_id, current_user)
        return ResponseModel(
            data=storages,
            message="Lấy danh sách dung lượng của thiết bị thành công"
        )
    except NotFoundException as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi: {str(e)}"
        )