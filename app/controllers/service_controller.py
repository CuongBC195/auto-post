from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.database.database import get_db
from app.dto.service_dto import ServiceCreate, ServiceUpdate, ServiceRead, DeletedServiceWithBrands
from app.services.service_service import ServiceService
from app.dto.response import ResponseModel
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.logging.decorators import with_log_context

router = APIRouter(prefix="/services", tags=["Services"])

@router.get("/deleted-today", response_model=ResponseModel[List[DeletedServiceWithBrands]])
@with_log_context(
    event_action="service.deleted_today.list",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def get_deleted_services_today(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách các services đã bị xóa mềm trong ngày hôm nay.
    """
    try:
        services = await ServiceService.get_deleted_services_today(db, current_user.id)
        return ResponseModel.success(
            data=services,
            message="Lấy danh sách services đã xóa trong ngày thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("/restore-all-today", response_model=ResponseModel[dict])
@with_log_context(
    event_action="service.deleted_today.restore_all",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def restore_all_deleted_services_today(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Khôi phục tất cả các services đã bị xóa mềm trong ngày hôm nay.
    """
    try:
        result = await ServiceService.restore_all_deleted_services_today(db, current_user.id)
        return ResponseModel.success(
            data=result,
            message="Khôi phục tất cả services đã xóa trong ngày thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@router.post("", response_model=ResponseModel[ServiceRead])
@with_log_context(
    event_action="service.create",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def create_service(
    data: ServiceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        service = await ServiceService.create_service(db, data, current_user.id)
        return ResponseModel.success(data=service, message="Tạo dịch vụ thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{service_id}", response_model=ResponseModel[ServiceRead])
@with_log_context(
    event_action="service.get",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def get_service(
    service_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        service = await ServiceService.get_service(db, service_id)
        return ResponseModel.success(data=service, message="Lấy thông tin dịch vụ thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("", response_model=ResponseModel[List[ServiceRead]])
@with_log_context(
    event_action="service.list",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def get_all_services(
    skip: int = Query(0, ge=0),
    limit: int = Query(1000, ge=1, le=1000),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        total = await ServiceService.count_services(db, search, current_user.id)
        services = await ServiceService.get_all_services(db, skip, limit, search, current_user.id)
        return ResponseModel(
            data=services,
            message="Lấy danh sách dịch vụ thành công",
            metadata={
                "total": total,
                "page": skip // limit + 1,
                "limit": limit,
                "total_pages": (total + limit - 1) // limit
            }
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.put("/{service_id}", response_model=ResponseModel[ServiceRead])
@with_log_context(
    event_action="service.update",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def update_service(
    service_id: uuid.UUID,
    data: ServiceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        service = await ServiceService.update_service(db, service_id, data)
        return ResponseModel.success(data=service, message="Cập nhật dịch vụ thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.delete("/bulk", response_model=ResponseModel[dict])
@with_log_context(
    event_action="service.bulk_delete",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def bulk_delete_services(
    service_ids: List[uuid.UUID],
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        if not service_ids:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Danh sách ID dịch vụ không được để trống")
        
        result = await ServiceService.bulk_delete_services(db, service_ids)
        
        if result["error_count"] > 0:
            message = f"Xóa thành công {result['success_count']} dịch vụ, {result['error_count']} dịch vụ lỗi"
        else:
            message = f"Xóa thành công {result['success_count']} dịch vụ"
            
        return ResponseModel.success(data=result, message=message)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.delete("/{service_id}", response_model=ResponseModel[bool])
@with_log_context(
    event_action="service.delete",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def delete_service(
    service_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        result = await ServiceService.delete_service(db, service_id)
        return ResponseModel.success(data=result, message="Xóa mềm dịch vụ thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# (Đã khai báo ở trên: /deleted-today và /restore-all-today)

@router.post("/{service_id}/restore", response_model=ResponseModel[bool])
@with_log_context(
    event_action="service.restore",
    event_category="service",
    source_layer="controller",
    source_controller="service_controller",
)
async def restore_service(
    service_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        result = await ServiceService.restore_service(db, service_id)
        return ResponseModel.success(data=result, message="Khôi phục dịch vụ thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

# (Loại bỏ các định nghĩa trùng lặp ở cuối file)