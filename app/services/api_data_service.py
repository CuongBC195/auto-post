import httpx
import os
import json
import uuid
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import BackgroundTasks, HTTPException
import logging

from app.dto.product_component_dto import ProductComponentCreate
from app.services.product_component_service import ProductComponentService
from app.services.chatbot_service import ChatbotService
from app.models.user import User

logger = logging.getLogger(__name__)

class ApiDataService:
    """Service để xử lý đồng bộ dữ liệu từ API bên ngoài."""
    
    @staticmethod
    def _clean_data(data: Dict[str, Any]) -> Dict[str, Any]:
        """Clean data to ensure all values are JSON serializable and safe for string operations."""
        clean_data = {}
        for key, value in data.items():
            if value is None:
                clean_data[key] = None
            elif isinstance(value, (str, int, float, bool)):
                clean_data[key] = value
            elif isinstance(value, list):
                clean_data[key] = value
            elif isinstance(value, dict):
                clean_data[key] = value
            else:
                # Convert any other types (including UUID) to string
                clean_data[key] = str(value)
        return clean_data
    
    @staticmethod
    async def sync_product_components_from_api(
        db: AsyncSession,
        user_id: str,
        background_tasks: BackgroundTasks,
        current_user: User
    ) -> Dict[str, int]:
        """
        Đồng bộ dữ liệu linh kiện từ API bên ngoài.
        
        Args:
            db: Database session
            user_id: ID của user hiện tại
            background_tasks: Background tasks để đồng bộ
            current_user: User hiện tại
            
        Returns:
            Dict chứa thống kê đồng bộ
        """
        # Lấy URL API từ environment
        api_url = os.getenv("API_DATA")
        if not api_url:
            raise HTTPException(
                status_code=500,
                detail="Không tìm thấy cấu hình API_DATA trong environment"
            )
        
        try:
            # Gọi API để lấy dữ liệu
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(api_url)
                response.raise_for_status()
                api_data = response.json()
            
            # Khởi tạo counters
            total_synced = 0
            total_created = 0
            total_updated = 0
            total_skipped = 0
            
            # Xử lý từng sản phẩm
            if isinstance(api_data, list):
                products = api_data
            else:
                products = api_data.get('data', []) if isinstance(api_data, dict) else []
            
            for product_data in products:
                # Clean main product data first
                clean_product_data = ApiDataService._clean_data(product_data)
                
                # Xử lý sản phẩm chính
                main_result = await ApiDataService._process_single_product(
                    db=db,
                    product_data=clean_product_data,
                    user_id=user_id,
                    background_tasks=background_tasks,
                    current_user=current_user,
                    is_variant=False
                )
                
                if main_result["action"] == "created":
                    total_created += 1
                elif main_result["action"] == "updated":
                    total_updated += 1
                elif main_result["action"] == "skipped":
                    total_skipped += 1
                
                total_synced += 1
                
                # Xử lý các biến thể trong list_extend
                list_extend = clean_product_data.get("list_extend", [])
                for variant_data in list_extend:
                    # Kết hợp thông tin từ sản phẩm chính (cleaned) và biến thể
                    combined_variant = {
                        **clean_product_data,  # Already cleaned main product data
                        **ApiDataService._clean_data(variant_data),  # Clean variant data
                        "parent_code": clean_product_data.get("code"),  # Lưu mã sản phẩm gốc
                        "parent_name": clean_product_data.get("name"),  # Lưu tên sản phẩm gốc
                    }
                    
                    variant_result = await ApiDataService._process_single_product(
                        db=db,
                        product_data=combined_variant,
                        user_id=user_id,
                        background_tasks=background_tasks,
                        current_user=current_user,
                        is_variant=True
                    )
                    
                    if variant_result["action"] == "created":
                        total_created += 1
                    elif variant_result["action"] == "updated":
                        total_updated += 1
                    elif variant_result["action"] == "skipped":
                        total_skipped += 1
                    
                    total_synced += 1
            
            return {
                "total_synced": total_synced,
                "total_created": total_created,
                "total_updated": total_updated,
                "total_skipped": total_skipped
            }
            
        except httpx.HTTPError as e:
            logger.error(f"Lỗi gọi API: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Lỗi kết nối đến API: {str(e)}"
            )
        except Exception as e:
            logger.error(f"Lỗi đồng bộ dữ liệu: {e}")
            raise HTTPException(
                status_code=500,
                detail=f"Lỗi xử lý dữ liệu: {str(e)}"
            )
    
    @staticmethod
    async def _process_single_product(
        db: AsyncSession,
        product_data: Dict[str, Any],
        user_id: str,
        background_tasks: BackgroundTasks,
        current_user: User,
        is_variant: bool = False
    ) -> Dict[str, str]:
        """
        Xử lý một sản phẩm đơn lẻ.
        
        Args:
            db: Database session
            product_data: Dữ liệu sản phẩm từ API
            user_id: ID của user
            background_tasks: Background tasks
            current_user: User hiện tại
            is_variant: Có phải là biến thể không
            
        Returns:
            Dict với action: "created", "updated", hoặc "skipped"
        """
        try:
            # Map dữ liệu từ API sang ProductComponentCreate
            component_data = await ApiDataService._map_api_data_to_component(
                product_data, user_id, is_variant
            )
            
            # Kiểm tra xem sản phẩm đã tồn tại chưa (dựa trên product_code)
            existing_component = await ProductComponentService.get_product_component_by_code(
                db=db, 
                product_code=component_data.product_code, 
                user_id=user_id
            )
            
            if existing_component:
                # Cập nhật sản phẩm hiện có
                from app.dto.product_component_dto import ProductComponentUpdate
                update_data = ProductComponentUpdate(**component_data.dict(exclude_unset=True))
                
                updated_component = await ProductComponentService.update_product_component_with_sync(
                    db=db,
                    product_component_id=existing_component.id,
                    data=update_data,
                    user=current_user
                )
                
                # Background tasks cho update
                background_tasks.add_task(
                    ChatbotService.update_product_component, 
                    updated_component.id, 
                    current_user
                )
                background_tasks.add_task(
                    ChatbotService.update_product_component_in_custom, 
                    updated_component.id, 
                    current_user
                )
                
                return {"action": "updated", "component_id": str(updated_component.id)}
            else:
                # Tạo sản phẩm mới
                created_component = await ProductComponentService.create_product_component_with_sync(
                    db=db,
                    data=component_data,
                    user=current_user
                )
                
                # Background tasks cho create
                background_tasks.add_task(
                    ChatbotService.add_product_component, 
                    created_component.id, 
                    current_user
                )
                background_tasks.add_task(
                    ChatbotService.add_product_component_to_custom, 
                    created_component.id, 
                    current_user
                )
                
                return {"action": "created", "component_id": str(created_component.id)}
                
        except Exception as e:
            logger.error(f"Lỗi xử lý sản phẩm {product_data.get('code', 'unknown')}: {e}")
            return {"action": "skipped", "error": str(e)}
    
    @staticmethod
    async def _map_api_data_to_component(
        product_data: Dict[str, Any], 
        user_id, 
        is_variant: bool = False
    ) -> ProductComponentCreate:
        """
        Map dữ liệu từ API sang ProductComponentCreate.
        
        Args:
            product_data: Dữ liệu từ API
            user_id: ID của user
            is_variant: Có phải là biến thể không
            
        Returns:
            ProductComponentCreate object
        """
        # Use utility function to clean data
        product_data = ApiDataService._clean_data(product_data)
        # Xử lý category từ category_name
        category_name = product_data.get("category_name") or ""
        category = category_name.split(">>")[-1].strip() if category_name else "Khác"
        
        # Xử lý manufacturer từ manufactory_name
        manufactory_name = product_data.get("manufactory_name")
        manufacturer = manufactory_name.strip() if manufactory_name else "Không xác định"
        
        # Xử lý tên sản phẩm
        raw_name = product_data.get("name")
        # Convert to string nếu không phải string
        if raw_name is not None and not isinstance(raw_name, str):
            raw_name = str(raw_name)
        name = raw_name.strip() if raw_name else ""
        
        # Xử lý thuộc tính cho biến thể
        variant_properties = []
        if is_variant and "parent_code" in product_data:
            # Lấy tên sản phẩm gốc từ parent
            parent_name = product_data.get("parent_name", "")
            if parent_name:
                name = parent_name  # Sử dụng tên sản phẩm gốc
            
            # Chuyển variant name thành thuộc tính
            variant_name = raw_name.strip() if raw_name else ""
            if ":" in variant_name:
                # Parse "MODEL:TD2 - D" thành thuộc tính
                parts = variant_name.split(":", 1)
                if len(parts) == 2:
                    property_key = parts[0].strip()  # "MODEL"
                    property_value = parts[1].strip()  # "TD2 - D"
                    variant_properties.append({
                        "key": property_key,
                        "values": [property_value]
                    })
            else:
                # Nếu không có ":", sử dụng toàn bộ làm thuộc tính "Variant"
                if variant_name:
                    variant_properties.append({
                        "key": "Biến thể",
                        "values": [variant_name]
                    })
        
        # Tạo properties cho database - theo format của ProductComponentsTab
        # Properties trong DB là JSON array của các thuộc tính
        final_properties = variant_properties.copy() if variant_properties else []
        
        # Thêm metadata properties (hidden từ user nhưng cần cho system)
        metadata = {
            "is_variant": is_variant,
            "parent_code": product_data.get("parent_code") if is_variant else None,
            "api_id": product_data.get("id"),
            "synced_from_api": True
        }
        
        # Store metadata riêng nếu cần (có thể thêm vào description hoặc notes)
        if is_variant:
            description_extra = f" [Biến thể của {product_data.get('parent_code', '')}]"
        else:
            description_extra = ""
        
        # Xử lý các field có thể None
        content = product_data.get("content")
        description = (content.strip() if content else "Không có mô tả") + description_extra
        
        image = product_data.get("image")
        product_photo = image.strip() if image else None
        
        link = product_data.get("link")
        product_link = link.strip() if link else None
        
        warranty = product_data.get("warranty")
        guarantee = warranty.strip() if warranty else None
        
        # Handle user_id - ensure it's proper UUID type for DTO
        if isinstance(user_id, str):
            user_uuid = uuid.UUID(user_id)
        elif isinstance(user_id, uuid.UUID):
            user_uuid = user_id
        else:
            user_uuid = uuid.UUID(str(user_id))
        
        # Tạo object ProductComponentCreate với mapping đúng field names
        return ProductComponentCreate(
            user_id=user_uuid,  # Ensure it's UUID type
            product_code=product_data.get("code") or "",
            product_name=name or "Sản phẩm",  # Đảm bảo không None
            description=description,
            amount=float(product_data.get("price", 0)) if product_data.get("price") else 0.0,  # price -> amount
            wholesale_price=float(product_data.get("price_wholesale", 0)) if product_data.get("price_wholesale") else None,
            category=category,
            trademark=manufacturer,  # manufacturer -> trademark
            stock=int(product_data.get("quantity", 0)) if product_data.get("quantity") else 0,  # quantity -> stock
            product_photo=product_photo,  # image_url -> product_photo
            product_link=product_link,
            guarantee=guarantee,  # warranty_info -> guarantee
            properties=json.dumps(final_properties)  # Convert properties array to JSON string
        )
