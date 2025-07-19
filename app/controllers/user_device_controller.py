from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional, Dict, Any
import uuid
import io

from app.database.database import get_db
from app.dto.user_device_dto import UserDeviceCreate, UserDeviceUpdate, UserDeviceRead, UserDeviceDetailRead
from app.services.user_device_service import UserDeviceService
from app.services.excel_service import ExcelService
from app.dto.response import ResponseModel
from app.dto.excel_dto import ImportResult
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User

# Tạo router
router = APIRouter(prefix="/user-devices", tags=["User Devices"])


@router.post("/import", response_model=ResponseModel[ImportResult])
async def import_user_devices(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Import danh sách thiết bị người dùng từ file Excel.
    """
    # Tất cả người dùng đều có quyền import thiết bị của họ
    try:
        # Đọc nội dung file
        file_content = await file.read()
        
        # Import dữ liệu với user_id của người dùng hiện tại
        result = await ExcelService.import_user_devices(db, file_content, current_user.id)
        return ResponseModel.success(
            data=result,
            message="Import danh sách thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/export", response_class=StreamingResponse)
async def export_user_devices(
    user_id: Optional[uuid.UUID] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Export danh sách thiết bị người dùng ra file Excel.
    Nếu user_id được cung cấp, chỉ export thiết bị của người dùng đó.
    Nếu không, export tất cả thiết bị (chỉ admin).
    """
    try:
        # Nếu user_id được cung cấp
        if user_id:
            # Nếu không phải admin, chỉ có thể export thiết bị của chính mình
            if not current_user.is_admin and user_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Không có quyền thực hiện hành động này"
                )
            
            # Lấy danh sách thiết bị của người dùng
            user_devices = await UserDeviceService.get_user_devices_by_user_id(db, user_id, with_details=True)
            filename = f"user_devices_{user_id}.xlsx"
        else:
            # Nếu không cung cấp user_id, export tất cả thiết bị (chỉ admin)
            if not current_user.is_admin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Không có quyền thực hiện hành động này"
                )
            
            # Lấy tất cả thiết bị
            user_devices = await UserDeviceService.get_all_user_devices(db, 0, 1000, with_details=True)
            filename = "all_user_devices.xlsx"
        
        # Export ra Excel
        excel_data = await ExcelService.export_user_devices(db, user_devices)
        
        return StreamingResponse(
            io.BytesIO(excel_data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/export/my-devices", response_class=StreamingResponse)
async def export_my_devices(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Export danh sách thiết bị của người dùng hiện tại ra file Excel.
    """
    try:
        # Lấy danh sách thiết bị của người dùng hiện tại
        user_devices = await UserDeviceService.get_user_devices_by_user_id(db, current_user.id, with_details=True)
        filename = f"my_devices.xlsx"
        
        # Export ra Excel
        excel_data = await ExcelService.export_user_devices(db, user_devices)
        
        return StreamingResponse(
            io.BytesIO(excel_data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/template", response_class=StreamingResponse)
async def get_import_template(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tải xuống template Excel để import thiết bị người dùng.
    """
    # Tất cả người dùng đều có quyền tải template
    try:
        # Tạo template Excel
        excel_data, _ = await ExcelService.generate_template(db)
        
        return StreamingResponse(
            io.BytesIO(excel_data),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=user_device_template.xlsx"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.post("", response_model=ResponseModel[UserDeviceRead])
async def create_user_device(
    data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tạo thiết bị người dùng mới.
    """
    try:
        # Tự động sử dụng ID của người dùng hiện tại từ token
        # Chuyển đổi dữ liệu từ dict sang UserDeviceCreate
        device_data = UserDeviceCreate(
            user_id=current_user.id,  # Lấy user_id từ token
            device_info_id=data.get("device_info_id"),
            color_id=data.get("color_id"),
            device_storage_id=data.get("storage_id"),
            product_code=data.get("product_code"),  # Mã sản phẩm (tự động tạo nếu không cung cấp)
            warranty=data.get("warranty"),
            device_condition=data.get("device_condition"),
            device_type=data.get("device_type"),
            battery_condition=data.get("battery_condition"),
            price=data.get("price"),
            inventory=data.get("inventory"),
            notes=data.get("notes")
        )
        
        user_device = await UserDeviceService.create_user_device(db, device_data)
        return ResponseModel.success(
            data=user_device,
            message="Tạo thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/my-devices", response_model=ResponseModel[List[UserDeviceDetailRead]])
async def get_my_devices(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách thiết bị của người dùng hiện tại với đầy đủ chi tiết.
    """
    try:
        user_devices = await UserDeviceService.get_user_devices_by_user_id(db, current_user.id, with_details=True)
        return ResponseModel.success(
            data=user_devices,
            message="Lấy danh sách thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("/{device_id}", response_model=ResponseModel[UserDeviceDetailRead])
async def get_user_device(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy thông tin thiết bị người dùng theo ID với đầy đủ chi tiết.
    """
    try:
        user_device = await UserDeviceService.get_user_device(db, device_id, with_details=True)
        
        # Nếu không phải admin, chỉ có thể xem thiết bị của chính mình
        if not current_user.is_admin and user_device.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Không có quyền thực hiện hành động này"
            )
        
        return ResponseModel.success(
            data=user_device,
            message="Lấy thông tin thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )


@router.get("/user/{user_id}", response_model=ResponseModel[List[UserDeviceDetailRead]])
async def get_user_devices_by_user_id(
    user_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách thiết bị của một người dùng với đầy đủ chi tiết.
    Chỉ admin hoặc chính người dùng đó mới có quyền xem.
    """
    # Nếu không phải admin, chỉ có thể xem thiết bị của chính mình
    if not current_user.is_admin and user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không có quyền thực hiện hành động này"
        )
    
    try:
        user_devices = await UserDeviceService.get_user_devices_by_user_id(db, user_id, with_details=True)
        return ResponseModel.success(
            data=user_devices,
            message="Lấy danh sách thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.get("", response_model=ResponseModel[List[UserDeviceDetailRead]])
async def get_all_user_devices(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách thiết bị người dùng với phân trang và đầy đủ chi tiết.
    Chỉ admin mới có quyền xem tất cả thiết bị.
    """
    # Chỉ admin mới có quyền xem tất cả thiết bị
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Không có quyền thực hiện hành động này"
        )
    
    try:
        user_devices = await UserDeviceService.get_all_user_devices(db, skip, limit, with_details=True)
        return ResponseModel.success(
            data=user_devices,
            message="Lấy danh sách thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.put("/{device_id}", response_model=ResponseModel[UserDeviceRead])
async def update_user_device(
    device_id: uuid.UUID,
    data: UserDeviceUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Cập nhật thông tin thiết bị người dùng.
    """
    try:
        # Lấy thông tin thiết bị hiện tại để kiểm tra quyền
        current_device = await UserDeviceService.get_user_device(db, device_id)
        
        # Nếu không phải admin, chỉ có thể cập nhật thiết bị của chính mình
        if not current_user.is_admin and current_device.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Không có quyền thực hiện hành động này"
            )
        
        user_device = await UserDeviceService.update_user_device(db, device_id, data)
        return ResponseModel.success(
            data=user_device,
            message="Cập nhật thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@router.delete("/{device_id}", response_model=ResponseModel[bool])
async def delete_user_device(
    device_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa thiết bị người dùng.
    """
    try:
        # Lấy thông tin thiết bị hiện tại để kiểm tra quyền
        current_device = await UserDeviceService.get_user_device(db, device_id)
        
        # Nếu không phải admin, chỉ có thể xóa thiết bị của chính mình
        if not current_user.is_admin and current_device.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Không có quyền thực hiện hành động này"
            )
        
        result = await UserDeviceService.delete_user_device(db, device_id)
        return ResponseModel.success(
            data=result,
            message="Xóa thiết bị người dùng thành công"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )