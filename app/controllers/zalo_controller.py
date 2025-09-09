from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import json
import asyncio
from typing import AsyncGenerator

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.configs.settings import settings

router = APIRouter()

# URL của zaloapi service
ZALO_API_BASE_URL = "http://localhost:3000"  # Base URL cho zaloapi service

@router.get("/login-qr")
async def login_qr_stream(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Tạo QR code để đăng nhập Zalo và stream events.
    
    - **current_user**: Người dùng hiện tại được xác thực từ token
    """
    
    async def event_stream() -> AsyncGenerator[str, None]:
        try:
            # Gọi đến zaloapi service với user_id
            async with httpx.AsyncClient(timeout=300.0) as client:
                # Truyền user_id từ token vào query parameter (đúng endpoint: /api/auth/qr?key=)
                params = {
                    "key": str(current_user.id),  # Sử dụng user_id từ token làm session key
                }
                
                url = f"{ZALO_API_BASE_URL}/api/auth/qr"
                
                async with client.stream("GET", url, params=params) as response:
                    if response.status_code != 200:
                        error_data = {
                            "type": "error",
                            "error": f"Lỗi kết nối đến zaloapi service: {response.status_code}"
                        }
                        yield f"data: {json.dumps(error_data)}\n\n"
                        return
                    
                    async for chunk in response.aiter_text():
                        if chunk.strip():
                            # Forward the SSE data from zaloapi
                            yield chunk
                            
        except httpx.TimeoutException:
            error_data = {
                "type": "error", 
                "error": "Timeout khi kết nối đến zaloapi service"
            }
            yield f"data: {json.dumps(error_data)}\n\n"
            
        except httpx.ConnectError:
            error_data = {
                "type": "error",
                "error": "Không thể kết nối đến zaloapi service. Vui lòng kiểm tra service có đang chạy không."
            }
            yield f"data: {json.dumps(error_data)}\n\n"
            
        except Exception as e:
            error_data = {
                "type": "error",
                "error": f"Lỗi không xác định: {str(e)}"
            }
            yield f"data: {json.dumps(error_data)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )

@router.get("/status")
async def get_zalo_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Kiểm tra trạng thái kết nối Zalo của user hiện tại.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Kiểm tra trạng thái session của user
            session_key = str(current_user.id)
            url = f"{ZALO_API_BASE_URL}/api/auth/session/{session_key}"
            
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể kiểm tra trạng thái Zalo"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi kiểm tra trạng thái: {str(e)}"
        )

@router.delete("/logout")
async def logout_zalo(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Đăng xuất khỏi Zalo và xóa session.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Xóa session của user
            params = {"key": str(current_user.id)}
            url = f"{ZALO_API_BASE_URL}/auth/logout"
            
            response = await client.delete(url, params=params)
            
            if response.status_code == 200:
                return {"message": "Đã đăng xuất khỏi Zalo thành công"}
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể đăng xuất khỏi Zalo"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi đăng xuất: {str(e)}"
        )
