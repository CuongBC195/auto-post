from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Body, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user

from app.models.user import User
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
    file: UploadFile = None,
    user_id: str = None
) -> Dict[str, Any]:
    """
    Gọi API từ ChatbotMobileStore
    """
    try:
        async with httpx.AsyncClient() as client:
            url = f"{CHATBOT_API_BASE_URL}{endpoint}"
            headers = {}
            
            if method == "GET":
                response = await client.get(url, headers=headers)
            elif method == "POST":
                if file:
                    # Upload file
                    files = {"file": (file.filename, file.file, file.content_type)}
                    response = await client.post(url, files=files)
                else:
                    # Upload text
                    headers["Content-Type"] = "application/json"
                    response = await client.post(url, json=data, headers=headers)
            elif method == "PUT":
                if file:
                    # Replace file
                    files = {"file": (file.filename, file.file, file.content_type)}
                    response = await client.put(url, files=files)
                else:
                    # Replace text
                    headers["Content-Type"] = "application/json"
                    response = await client.put(url, json=data, headers=headers)
            elif method == "DELETE":
                response = await client.delete(url, headers=headers)
            else:
                raise HTTPException(status_code=400, detail="Method không được hỗ trợ")
            
            if response.status_code == 200:
                content_type = response.headers.get("content-type", "")
                if "application/json" in content_type:
                    return response.json()
                elif content_type.startswith("text/"):  # Nếu là plain text
                    return JSONResponse(content={"content": response.text})

                else:
                    # Các loại khác: file, ảnh, pdf...
                    return Response(content=response.content, media_type=content_type)
            else:
                raise HTTPException(status_code=response.status_code, detail=f"Lỗi từ ChatbotMobileStore: {response.text}")
                
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Không thể kết nối đến ChatbotMobileStore: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi gọi ChatbotMobileStore API: {str(e)}")

@router.post("/documents/upload-text")
async def upload_text(
    document_input: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Thêm dữ liệu văn bản thô vào cơ sở dữ liệu vector của người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được xác thực qua JWT token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/upload-text/{user_id}",
            method="POST",
            data=document_input,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/documents/upload-file")
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Thêm dữ liệu từ một tệp vào cơ sở dữ liệu vector của người dùng.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được xác thực qua JWT token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/upload-file/{user_id}",
            method="POST",
            file=file,
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents/list")
async def list_documents(
    limit: int = 100, 
    offset: int = 0,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Liệt kê tất cả các document trong class `document_{user_id}`.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/documents/{user_id}?limit={limit}&offset={offset}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents-original/list")
async def list_documents_original(
    source: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Liệt kê tất cả các document trong class `document_{user_id}`.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/document-original/{user_id}?source={source}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/documents/delete-all")
async def delete_all_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa tất cả dữ liệu cho người dùng (xóa collection `document_{user_id}`).
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/documents/{user_id}",
            method="DELETE",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/documents/delete-by-source")
async def delete_documents_by_source(
    source: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa tất cả documents theo source cụ thể.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/sources/{user_id}?source={source}",
            method="DELETE",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents/sources")
async def list_document_sources(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy danh sách các source của documents.
    Gọi API từ ChatbotMobileStore.
    """
    try:
        # Lấy user_id từ current_user (đã được giải mã từ token)
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        result = await call_chatbot_api(
            endpoint=f"/sources/{user_id}",
            method="GET",
            user_id=user_id
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Store Info API endpoints for ChatbotCustom integration

@router.post("/documents/store-info")
async def create_or_update_store_info(
    store_info: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Tạo mới hoặc cập nhật thông tin cửa hàng.
    Gọi API từ ChatbotCustom.
    """
    try:
        # Lấy user_id từ current_user
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        # Gọi API ChatbotCustom để lưu thông tin cửa hàng
        chatbot_custom_url = os.getenv("CHATBOT_CUSTOM_API_BASE_URL", "http://localhost:8002")
        
        async with httpx.AsyncClient() as client:
            url = f"{chatbot_custom_url}/{user_id}"
            headers = {"Content-Type": "application/json"}
            response = await client.post(url, json=store_info, headers=headers)
            
            if response.status_code in [200, 201]:
                return response.json()
            else:
                raise HTTPException(status_code=response.status_code, detail=f"Lỗi từ ChatbotCustom: {response.text}")
                
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Không thể kết nối đến ChatbotCustom: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lưu thông tin cửa hàng: {str(e)}")

@router.get("/documents/store-info")
async def get_store_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lấy thông tin cửa hàng của người dùng hiện tại.
    Gọi API từ ChatbotCustom.
    """
    try:
        # Lấy user_id từ current_user
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        # Gọi API ChatbotCustom để lấy thông tin cửa hàng
        chatbot_custom_url = os.getenv("CHATBOT_CUSTOM_API_BASE_URL", "http://localhost:8002")
        
        async with httpx.AsyncClient() as client:
            url = f"{chatbot_custom_url}/{user_id}"
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                # Trả về thông tin mặc định nếu chưa có
                return {
                    "store_name": "",
                    "store_address": "", 
                    "store_phone": "",
                    "store_email": "",
                    "store_website": "",
                    "store_facebook": "",
                    "store_address_map": "",
                    "store_image": "",
                    "info_more": ""
                }
            else:
                raise HTTPException(status_code=response.status_code, detail=f"Lỗi từ ChatbotCustom: {response.text}")
                
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Không thể kết nối đến ChatbotCustom: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi lấy thông tin cửa hàng: {str(e)}")

@router.delete("/documents/store-info")
async def delete_store_info(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Xóa thông tin cửa hàng của người dùng hiện tại.
    Gọi API từ ChatbotCustom.
    """
    try:
        # Lấy user_id từ current_user
        user_id = str(current_user.id)
        if not user_id:
            raise HTTPException(status_code=400, detail="Không thể xác định người dùng")
            
        # Gọi API ChatbotCustom để xóa thông tin cửa hàng
        chatbot_custom_url = os.getenv("CHATBOT_CUSTOM_API_BASE_URL", "http://localhost:8002")
        
        async with httpx.AsyncClient() as client:
            url = f"{chatbot_custom_url}/{user_id}"
            response = await client.delete(url)
            
            if response.status_code in [200, 204]:
                return {"message": "Đã xóa thông tin cửa hàng thành công"}
            else:
                raise HTTPException(status_code=response.status_code, detail=f"Lỗi từ ChatbotCustom: {response.text}")
                
    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Không thể kết nối đến ChatbotCustom: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Lỗi khi xóa thông tin cửa hàng: {str(e)}")

        