from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import uuid
from typing import List

from app.database.database import get_db
from app.models.user import User
from app.middlewares.auth_middleware import get_current_user
from app.services.device_color_service import DeviceColorService
from app.dto.device_color_dto import DeviceColorCreate, DeviceColorRead, DeviceColorWithColorRead
from app.dto.color_dto import ColorRead
from app.dto.response import ResponseModel
from app.exceptions.not_found_exception import NotFoundException


router = APIRouter(
    prefix="/device-colors",
    tags=["Device Colors"]
)


@router.get("", response_model=ResponseModel[List[DeviceColorWithColorRead]])
async def get_all_device_colors(
    skip: int = 0,
    limit: int = 10,
    search: str = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy tất cả các liên kết giữa thiết bị và màu sắc với phân trang và tìm kiếm.
    """
    try:
        device_colors, total = await DeviceColorService.get_all_device_colors(db, skip, limit, search)
        total_pages = (total + limit - 1) // limit
        return ResponseModel(
            data=device_colors,
            message="Lấy danh sách liên kết thiết bị-màu sắc thành công",
            total=total,
            totalPages=total_pages
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi: {str(e)}"
        )


@router.post("", response_model=ResponseModel[DeviceColorRead])
async def create_device_color(
    data: DeviceColorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tạo một liên kết giữa thiết bị và màu sắc mới.
    """
    try:
        device_color = await DeviceColorService.create_device_color(db, data)
        return ResponseModel(
            data=device_color,
            message="Tạo liên kết giữa thiết bị và màu sắc thành công"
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


@router.get("/{device_color_id}", response_model=ResponseModel[DeviceColorRead])
async def get_device_color(
    device_color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy thông tin liên kết giữa thiết bị và màu sắc theo ID.
    """
    try:
        device_color = await DeviceColorService.get_device_color(db, device_color_id)
        return ResponseModel(
            data=device_color,
            message="Lấy thông tin liên kết giữa thiết bị và màu sắc thành công"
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


@router.get("/device/{device_info_id}", response_model=ResponseModel[List[DeviceColorRead]])
async def get_device_colors_by_device_info_id(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
    """
    try:
        device_colors = await DeviceColorService.get_device_colors_by_device_info_id(db, device_info_id)
        return ResponseModel(
            data=device_colors,
            message="Lấy danh sách liên kết giữa thiết bị và màu sắc thành công"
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


@router.get("/device/{device_info_id}/with-color", response_model=ResponseModel[List[DeviceColorWithColorRead]])
async def get_device_colors_with_color_by_device_info_id(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị kèm thông tin màu sắc.
    """
    try:
        device_colors = await DeviceColorService.get_device_colors_with_color_by_device_info_id(db, device_info_id)
        return ResponseModel(
            data=device_colors,
            message="Lấy danh sách liên kết giữa thiết bị và màu sắc kèm thông tin màu sắc thành công"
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


@router.get("/device/{device_info_id}/colors", response_model=ResponseModel[List[ColorRead]])
async def get_colors_by_device_info_id(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy tất cả các màu sắc của một thiết bị theo ID của thiết bị.
    """
    try:
        colors = await DeviceColorService.get_colors_by_device_info_id(db, device_info_id)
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


@router.delete("/{device_color_id}", response_model=ResponseModel[bool])
async def delete_device_color(
    device_color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa một liên kết giữa thiết bị và màu sắc.
    """
    try:
        result = await DeviceColorService.delete_device_color(db, device_color_id)
        return ResponseModel(
            data=result,
            message="Xóa liên kết giữa thiết bị và màu sắc thành công"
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


@router.delete("/device/{device_info_id}", response_model=ResponseModel[bool])
async def delete_device_colors_by_device_info_id(
    device_info_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
    """
    try:
        result = await DeviceColorService.delete_device_colors_by_device_info_id(db, device_info_id)
        return ResponseModel(
            data=result,
            message="Xóa tất cả liên kết giữa thiết bị và màu sắc thành công"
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