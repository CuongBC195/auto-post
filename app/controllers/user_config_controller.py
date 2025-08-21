from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
import httpx
import os
from typing import Dict, Any

router = APIRouter()

# URL của ChatbotMobileStore API
CHATBOT_API_BASE_URL = os.getenv("CHATBOT_API_BASE_URL", "http://localhost:8001")

async def call_chatbot_api(
    endpoint: str, 
    method: str = "GET", 
    data: Dict[str, Any] = None,
    user_id: str = None
) -> Dict[str, Any]:
    """
    Gọi API từ ChatbotMobileStore
    """
    try:
        async with httpx.AsyncClient() as client:
            url = f"{CHATBOT_API_BASE_URL}{endpoint}"
            headers = {"Content-Type": "application/json"}
            
            if method == "GET":
                response = await client.get(url, headers=headers)
            elif method == "PUT":
                response = await client.put(url, json=data, headers=headers)
            elif method == "DELETE":
                response = await client.delete(url, headers=headers)
            else:
                raise HTTPException(status_code=400, detail="Method không được hỗ trợ")
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(status_code=response.status_code, detail=f"Lỗi từ ChatbotMobileStore: {response.text}")
                
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Không thể kết nối đến ChatbotMobileStore: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi gọi ChatbotMobileStore API: {str(e)}")

@router.put("/user-config/persona")
async def set_persona_config(
    config: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Cấu hình hoặc cập nhật vai trò và tên cho chatbot AI của người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        # Gọi API config/persona từ ChatbotMobileStore
        result = await call_chatbot_api(
            endpoint=f"/config/persona/{user_id}",
            method="PUT",
            data=config,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-config/persona")
async def get_persona_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Lấy cấu hình vai trò và tên của chatbot AI cho một người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/persona/{user_id}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/user-config/persona")
async def delete_persona_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Xóa cấu hình vai trò và tên của chatbot AI, quay về mặc định.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/persona/{user_id}",
            method="DELETE",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/user-config/prompt")
async def set_prompt_config(
    config: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Thêm hoặc cập nhật system prompt tùy chỉnh cho người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/prompt/{user_id}",
            method="PUT",
            data=config,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-config/prompt")
async def get_prompt_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Lấy system prompt tùy chỉnh của một người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/prompt/{user_id}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/user-config/prompt")
async def delete_prompt_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Xóa system prompt tùy chỉnh của một người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/prompt/{user_id}",
            method="DELETE",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/user-config/service-feature")
async def set_service_feature_config(
    config: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Bật hoặc tắt chức năng tư vấn dịch vụ cho chatbot của người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/service-feature/{user_id}",
            method="PUT",
            data=config,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-config/service-feature")
async def get_service_feature_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Lấy trạng thái bật/tắt chức năng tư vấn dịch vụ của một người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/service-feature/{user_id}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/user-config/accessory-feature")
async def set_accessory_feature_config(
    config: Dict[str, Any],
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Bật hoặc tắt chức năng tư vấn phụ kiện cho chatbot của người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/accessory-feature/{user_id}",
            method="PUT",
            data=config,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-config/accessory-feature")
async def get_accessory_feature_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Lấy trạng thái bật/tắt chức năng tư vấn phụ kiện của một người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/config/accessory-feature/{user_id}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/user-config/all")
async def get_all_config(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    """
    Lấy tất cả cấu hình của một người dùng.
    Gọi các API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        # Gọi tất cả các API config
        persona_config = await call_chatbot_api(f"/config/persona/{user_id}", "GET", user_id=user_id)
        prompt_config = await call_chatbot_api(f"/config/prompt/{user_id}", "GET", user_id=user_id)
        service_config = await call_chatbot_api(f"/config/service-feature/{user_id}", "GET", user_id=user_id)
        accessory_config = await call_chatbot_api(f"/config/accessory-feature/{user_id}", "GET", user_id=user_id)
        
        # Tổng hợp kết quả
        return {
            "ai_name": persona_config.get("ai_name"),
            "ai_role": persona_config.get("ai_role"),
            "custom_prompt": prompt_config.get("custom_prompt"),
            "service_feature_enabled": service_config.get("enabled"),
            "accessory_feature_enabled": accessory_config.get("enabled")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) 