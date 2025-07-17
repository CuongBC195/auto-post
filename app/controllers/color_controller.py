from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.database.database import get_db
from app.dto.color_dto import ColorCreate, ColorUpdate, ColorRead
from app.dto.device_info_dto import DeviceInfoRead
from app.services.color_service import ColorService
from app.dto.response import ResponseModel
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.repositories.color_repository import ColorRepository
from app.exceptions.not_found_exception import NotFoundException

# Tạo router
router = APIRouter(prefix="/colors", tags=["Colors"])


@router.post("", response_model=ResponseModel[ColorRead])
async def create_color(
    data: ColorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tạo màu sắc mới.
    """
    # Chỉ admin mới có quyền tạo màu sắc
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không có quyền thực hiện hành động này"
        )
    
    try:
        color = await ColorService.create_color(db, data)
        return ResponseModel.success(
            data=color,
            message="Tạo màu sắc thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{color_id}", response_model=ResponseModel[ColorRead])
async def get_color(
    color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy thông tin màu sắc theo ID.
    """
    try:
        color = await ColorService.get_color(db, color_id)
        return ResponseModel.success(
            data=color,
            message="Lấy thông tin màu sắc thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/{color_id}/devices", response_model=ResponseModel[List[DeviceInfoRead]])
async def get_devices_by_color_id(
    color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách thiết bị theo ID của màu sắc.
    """
    try:
        devices = await ColorService.get_devices_by_color_id(db, color_id)
        return ResponseModel(
            data=devices,
            message="Lấy danh sách thiết bị theo màu sắc thành công"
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


@router.get("", response_model=ResponseModel[List[ColorRead]])
async def get_all_colors(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách màu sắc với phân trang và tìm kiếm.
    """
    try:
        # Kiểm tra xem đã có màu sắc mặc định chưa
        colors = await ColorService.get_all_colors(db, 0, 1)
        
        # Nếu chưa có màu sắc nào, tạo các màu sắc mặc định
        if not colors:
            default_colors = [
                "Đen", "Trắng", "Xám", "Bạc", "Vàng", "Đỏ", "Xanh lá", 
                "Xanh dương", "Hồng", "Tím", "Cam", "Nâu"
            ]
            
            for color_name in default_colors:
                color_data = ColorCreate(name=color_name)
                await ColorService.create_color(db, color_data)
        
        # Lấy tổng số màu sắc để phân trang
        total = await ColorService.count_colors(db, search)
        
        # Lấy danh sách màu sắc với phân trang và tìm kiếm
        colors = await ColorService.get_all_colors(db, skip, limit, search)
        
        return ResponseModel(
            data=colors,
            message="Lấy danh sách màu sắc thành công",
            metadata={
                "total": total,
                "page": skip // limit + 1,
                "limit": limit,
                "total_pages": (total + limit - 1) // limit
            }
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/{color_id}", response_model=ResponseModel[ColorRead])
async def update_color(
    color_id: uuid.UUID,
    data: ColorUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Cập nhật thông tin màu sắc.
    """
    # Chỉ admin mới có quyền cập nhật màu sắc
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không có quyền thực hiện hành động này"
        )
    
    try:
        color = await ColorService.update_color(db, color_id, data)
        return ResponseModel.success(
            data=color,
            message="Cập nhật màu sắc thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{color_id}", response_model=ResponseModel[bool])
async def delete_color(
    color_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa màu sắc.
    """
    # Chỉ admin mới có quyền xóa màu sắc
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không có quyền thực hiện hành động này"
        )
    
    try:
        result = await ColorService.delete_color(db, color_id)
        return ResponseModel.success(
            data=result,
            message="Xóa màu sắc thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )