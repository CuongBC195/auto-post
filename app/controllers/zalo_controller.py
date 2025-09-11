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
ZALO_API_BASE_URL = settings.ZALO_API_BASE_URL  # Base URL cho zaloapi service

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

@router.get("/conversations")
async def get_zalo_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy danh sách cuộc trò chuyện Zalo của user hiện tại.
    """
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            session_key = str(current_user.id)
            url = f"{ZALO_API_BASE_URL}/api/messages/threads/{session_key}"
            
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy danh sách cuộc trò chuyện"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy cuộc trò chuyện: {str(e)}"
        )

@router.get("/messages")
async def get_zalo_messages(
    thread_id: str = None,
    peer_id: str = None,
    limit: int = 50,
    order: str = "desc",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy tin nhắn từ một cuộc trò chuyện Zalo cụ thể.
    
    - **thread_id**: ID của thread (cho nhóm)
    - **peer_id**: ID của peer (cho chat 1-1)
    - **limit**: Số lượng tin nhắn tối đa (mặc định 50)
    - **order**: Thứ tự sắp xếp (asc/desc, mặc định desc)
    """
    if not thread_id and not peer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cần cung cấp thread_id hoặc peer_id"
        )
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            session_key = str(current_user.id)
            url = f"{ZALO_API_BASE_URL}/api/messages/conversation/{session_key}"
            
            params = {
                "limit": min(max(limit, 1), 200),
                "order": order if order in ["asc", "desc"] else "desc"
            }
            
            if thread_id:
                params["thread_id"] = thread_id
            if peer_id:
                params["peer_id"] = peer_id
            
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy tin nhắn"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy tin nhắn: {str(e)}"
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
                    detail="Lỗi khi đăng xuất khỏi Zalo"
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

@router.get("/conversations")
async def get_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy danh sách cuộc trò chuyện Zalo của user.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Sử dụng user_id làm session_key
            session_key = str(current_user.id)
            url = f"{ZALO_API_BASE_URL}/api/messages/threads/{session_key}"
            
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy danh sách cuộc trò chuyện"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy cuộc trò chuyện: {str(e)}"
        )

@router.get("/messages")
async def get_messages(
    thread_id: str = None,
    peer_id: str = None,
    limit: int = 50,
    order: str = "asc",
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy tin nhắn trong cuộc trò chuyện.
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Sử dụng user_id làm session_key
            session_key = str(current_user.id)
            
            params = {
                "limit": limit,
                "order": order
            }
            
            if thread_id:
                params["thread_id"] = thread_id
            if peer_id:
                params["peer_id"] = peer_id
                
            url = f"{ZALO_API_BASE_URL}/api/messages/conversation/{session_key}"
            
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy tin nhắn"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy tin nhắn: {str(e)}"
        )
