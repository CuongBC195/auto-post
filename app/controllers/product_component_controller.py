from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
import uuid
import io
from typing import Optional

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.dto.product_component_dto import ProductComponentCreate, ProductComponentUpdate, ProductComponentRead, PaginatedProductComponentResponse
from app.services.product_component_service import ProductComponentService
from app.models.user import User
from app.services.chatbot_service import ChatbotService
from app.exceptions.api_exceptions import NotFoundException
from app.services.excel_service import ExcelService
from fastapi import File, UploadFile
from app.services.chatbot_sync_service import ChatbotSyncService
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

@router.get("/export-sample", response_class=StreamingResponse)
async def export_sample_excel(
    current_user: User = Depends(get_current_user)
):
    """Xuất file Excel mẫu để import linh kiện."""
    # Tạo file Excel mẫu với các cột tiếng Việt
    excel_data = await ExcelService.export_sample_product_components()
    
    # Trả về file Excel mẫu
    return StreamingResponse(
        io.BytesIO(excel_data),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=mau_linh_kien.xlsx"}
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

@router.delete("/bulk", status_code=status.HTTP_200_OK)
async def bulk_delete_product_components(
    background_tasks: BackgroundTasks,
    product_component_ids: list[uuid.UUID] = Query(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Xóa hàng loạt thành phần sản phẩm."""
    if not product_component_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Vui lòng cung cấp danh sách ID để xóa"
        )
    
    # Lấy thông tin các thành phần sản phẩm trước khi xóa để đồng bộ
    product_components = []
    for product_component_id in product_component_ids:
        product_component = await ProductComponentService.get_product_component(db=db, product_component_id=product_component_id)
        if product_component.user_id != current_user.id and not current_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Bạn không có quyền xóa thành phần sản phẩm với ID {product_component_id}"
            )
        product_components.append(product_component)
    
    # Xóa hàng loạt linh kiện và đồng bộ với ChatbotCustom
    deleted_count = await ProductComponentService.bulk_delete_product_components_with_sync(
        db=db, 
        product_component_ids=product_component_ids, 
        user=current_user
    )
    
    # Đồng bộ xóa hàng loạt trên các hệ thống khác
    product_codes_for_mobile_store = [pc.product_code for pc in product_components if pc.product_code]
    if product_codes_for_mobile_store:
        background_tasks.add_task(ChatbotService.bulk_delete_product_components, product_codes_for_mobile_store, current_user)

    for component in product_components:
        background_tasks.add_task(ChatbotSyncService.sync_product_component, None, current_user, "delete", component.id)
    
    return {
        "message": f"Đã xóa thành công {deleted_count} thành phần sản phẩm",
        "deleted_count": deleted_count
    }

@router.delete("/all", status_code=status.HTTP_200_OK)
async def delete_all_product_components(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Xóa tất cả thành phần sản phẩm của người dùng hiện tại."""
    
    # Lấy tất cả product_codes trước khi xóa để đồng bộ
    all_components = await ProductComponentService.get_all_product_components(
        db=db, 
        skip=0, 
        limit=10000, # Giới hạn lớn để lấy hết
        user_id=current_user.id
    )
    product_codes = [pc.product_code for pc in all_components['data'] if pc.product_code]

    deleted_count = await ProductComponentService.delete_all_product_components(db=db, user_id=current_user.id)

    # Đồng bộ xóa tất cả trên các hệ thống khác
    if product_codes:
        background_tasks.add_task(ChatbotService.delete_all_product_components, current_user)
        # For ChatbotCustom, we still need to call sync for each item to be deleted
        all_component_ids = [pc.id for pc in all_components['data']]
        for component_id in all_component_ids:
            background_tasks.add_task(ChatbotSyncService.sync_product_component, None, current_user, "delete", component_id)

    return {
        "message": f"Đã xóa thành công {deleted_count} thành phần sản phẩm",
        "deleted_count": deleted_count
    }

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

@router.post("/sync-from-api", status_code=status.HTTP_200_OK)
async def sync_product_components_from_api(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Đồng bộ dữ liệu linh kiện từ API bên ngoài."""
    try:
        # Import service mới sẽ tạo
        from app.services.api_data_service import ApiDataService
        
        # Gọi service để đồng bộ dữ liệu
        sync_result = await ApiDataService.sync_product_components_from_api(
            db=db, 
            user_id=current_user.id,
            background_tasks=background_tasks,
            current_user=current_user
        )
        
        return {
            "message": "Đồng bộ dữ liệu thành công",
            "total_synced": sync_result["total_synced"],
            "total_created": sync_result["total_created"],
            "total_updated": sync_result["total_updated"],
            "total_skipped": sync_result["total_skipped"]
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi đồng bộ dữ liệu: {str(e)}"
        )


