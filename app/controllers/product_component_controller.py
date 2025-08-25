from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
from fastapi.responses import StreamingResponse
import io
import uuid

from app.database.database import get_db
from app.dto.product_component_dto import ProductComponentCreate, ProductComponentRead, ProductComponentUpdate
from app.services.product_component_service import ProductComponentService
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.services.excel_service import ExcelService
from app.services.chatbot_service import ChatbotService
from fastapi import File, UploadFile, BackgroundTasks

router = APIRouter()

@router.post("/", response_model=ProductComponentRead, status_code=status.HTTP_201_CREATED)
async def create_product_component(
    data: ProductComponentCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Tạo một thành phần sản phẩm mới."""
    # Cho phép người dùng đã xác thực tạo thành phần sản phẩm
    # Gán user_id từ người dùng hiện tại
    data.user_id = current_user.id
    
    # Tạo linh kiện và đồng bộ với ChatbotCustom
    created_component = await ProductComponentService.create_product_component_with_sync(db=db, data=data, user=current_user)
    
    # Thêm background task để đồng bộ với ChatbotMobileStore (Elasticsearch)
    background_tasks.add_task(ChatbotService.add_product_component, created_component.id, current_user)
    
    # Thêm background task để đồng bộ với ChatbotCustom (Hoàng Mai)
    background_tasks.add_task(ChatbotService.add_product_component_to_custom, created_component.id, current_user)
    
    return created_component

@router.get("/export", response_class=StreamingResponse)
async def export_product_components(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Xuất danh sách thành phần sản phẩm ra file Excel."""
    # Lấy tất cả thành phần sản phẩm của người dùng hiện tại
    product_components = await ProductComponentService.get_all_product_components(db=db, skip=0, limit=10000, user_id=current_user.id)
    
    # Xuất file Excel
    excel_data = await ExcelService.export_product_components(db=db, product_components=product_components)
    
    # Trả về file Excel
    return StreamingResponse(
        io.BytesIO(excel_data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=linh_kien.xlsx"}
    )

@router.post("/import")
async def import_product_components(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Nhập danh sách thành phần sản phẩm từ file Excel."""
    # Đọc nội dung file
    file_content = await file.read()
    
    # Nhập dữ liệu từ file Excel
    import_result = await ExcelService.import_product_components(
        db=db, 
        file_content=file_content, 
        user_id=current_user.id,
        background_tasks=background_tasks,
        current_user=current_user
    )
    
    return import_result

@router.get("/filter-options", response_model=dict)
async def get_filter_options(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy các tùy chọn bộ lọc cho thành phần sản phẩm."""
    return await ProductComponentService.get_filter_options(db=db, user_id=current_user.id)

@router.get("/{product_component_id}", response_model=ProductComponentRead)
async def get_product_component(
    product_component_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy thông tin thành phần sản phẩm theo ID."""
    # Cho phép người dùng đã xác thực xem thành phần sản phẩm
    product_component = await ProductComponentService.get_product_component(db=db, product_component_id=product_component_id)
    # Kiểm tra xem người dùng có quyền xem thành phần sản phẩm này không
    if product_component.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền xem thành phần sản phẩm này"
        )
    return product_component

@router.put("/{product_component_id}", response_model=ProductComponentRead)
async def update_product_component(
    product_component_id: uuid.UUID,
    data: ProductComponentUpdate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cập nhật thông tin thành phần sản phẩm."""
    # Cho phép người dùng đã xác thực cập nhật thành phần sản phẩm của họ
    product_component = await ProductComponentService.get_product_component(db=db, product_component_id=product_component_id)
    if product_component.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền cập nhật thành phần sản phẩm này"
        )
    
    # Cập nhật linh kiện và đồng bộ với ChatbotCustom
    updated_component = await ProductComponentService.update_product_component_with_sync(db=db, product_component_id=product_component_id, data=data, user=current_user)
    
    # Thêm background task để đồng bộ với ChatbotMobileStore (Elasticsearch)
    background_tasks.add_task(ChatbotService.update_product_component, updated_component.id, current_user)
    
    # Thêm background task để đồng bộ với ChatbotCustom (Hoàng Mai)
    background_tasks.add_task(ChatbotService.update_product_component_in_custom, updated_component.id, current_user)
    
    return updated_component

@router.get("/", response_model=dict)
async def get_all_product_components(
    request: Request,
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = None,
    category: Optional[str] = None,
    trademark: Optional[str] = None,
    price_range_min: Optional[float] = None,
    price_range_max: Optional[float] = None,
    sort_by: Optional[str] = None,
    sort_order: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy danh sách tất cả thành phần sản phẩm với phân trang, tìm kiếm và filter."""
    # Tạo dict filters từ các tham số query
    filters = {}
    if category:
        filters['category'] = category
    if trademark:
        filters['trademark'] = trademark
    
    # Xử lý các property filters (property_COMBO, property_RAM, etc.)
    for key, value in request.query_params.items():
        if key.startswith('property_') and value:
            filters[key] = value
    
    if price_range_min is not None:
        filters['price_range_min'] = price_range_min
    if price_range_max is not None:
        filters['price_range_max'] = price_range_max
    
    # Cho phép người dùng đã xác thực xem danh sách thành phần sản phẩm của họ
    return await ProductComponentService.get_all_product_components(
        db=db, 
        skip=skip, 
        limit=limit, 
        search=search,
        sort_by=sort_by, 
        sort_order=sort_order, 
        user_id=current_user.id,
        filters=filters if filters else None
    )

@router.delete("/{product_component_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product_component(
    product_component_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Xóa thành phần sản phẩm."""
    # Cho phép người dùng đã xác thực xóa thành phần sản phẩm của họ
    product_component = await ProductComponentService.get_product_component(db=db, product_component_id=product_component_id)
    if product_component.user_id != current_user.id and not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bạn không có quyền xóa thành phần sản phẩm này"
        )
    
    # Lưu product_code trước khi xóa để sử dụng trong background task
    product_code = product_component.product_code
    
    # Xóa linh kiện và đồng bộ với ChatbotCustom
    success = await ProductComponentService.delete_product_component_with_sync(db=db, product_component_id=product_component_id, user=current_user)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy thành phần sản phẩm"
        )
    
    # Thêm background task để đồng bộ với ChatbotMobileStore (Elasticsearch)
    if product_code:
        background_tasks.add_task(ChatbotService.delete_product_component, product_code, current_user)
    
    # Thêm background task để đồng bộ với ChatbotCustom (Hoàng Mai)
    background_tasks.add_task(ChatbotService.delete_product_component_from_custom, product_code, current_user)
    
    return {"message": "Thành phần sản phẩm đã được xóa thành công"}
