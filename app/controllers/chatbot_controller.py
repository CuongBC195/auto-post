from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.database.database import get_db
from app.middlewares.api_key_middleware import get_user_for_chatbot
from app.models.user import User
from app.dto.chatbot_dto import ChatRequest
from app.dto.response import ResponseModel
from app.services.chatbot_service import ChatbotService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Chatbot"])

@router.post("/chat")
async def chat_endpoint(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot) # Nhận tuple (user, scopes)
):
    try:
        # Unpack auth result
        current_user, scopes = auth_result
        
        # Logic lấy API key của LLM provider (Gemini/OpenAI) vẫn như cũ
        api_key = request.api_key
        if not api_key:
            if request.llm_provider == "google_genai":
                api_key = current_user.gemini_api_key
            elif request.llm_provider == "openai":
                api_key = current_user.openai_api_key
        
        # Decrypt the API key if it exists
        if api_key:
            try:
                from app.utils.crypto import token_encryption
                api_key = token_encryption.decrypt(api_key)
            except Exception as e:
                logger.error(f"Error decrypting API key: {e}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Lỗi khi giải mã API key."
                )
        
        # Validate that api_key exists
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Bạn chưa thêm API key bên trang cấu hình."
            )
        
        # Prefer provided thread_id (e.g., from Zalo thread) if available; otherwise use user_id
        thread_id = str(request.thread_id) if getattr(request, 'thread_id', None) else str(current_user.id)
        customer_id = str(current_user.id)
        
        logger.info(f"Chatbot request - User: {current_user.id}, Scopes: {scopes}")
        
        if request.stream:
            return StreamingResponse(
                ChatbotService.stream_chat_with_bot(
                    thread_id=thread_id,
                    query=request.query,
                    customer_id=customer_id,
                    llm_provider=request.llm_provider,
                    api_key=api_key,
                    scopes=scopes,
                    image_url=getattr(request, 'image_url', None),
                    image_base64=getattr(request, 'image_base64', None),
                ),
                media_type="text/event-stream"
            )
        else:
            response = await ChatbotService.chat_with_bot(
                thread_id=thread_id,
                query=request.query,
                customer_id=customer_id,
                llm_provider=request.llm_provider,
                api_key=api_key,
                scopes=scopes,
                image_url=getattr(request, 'image_url', None),
                image_base64=getattr(request, 'image_base64', None),
            )
            return ResponseModel.success(data=response, message="Chatbot response")
    except HTTPException:
        # Re-raise HTTP exceptions without modification
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/clear-history-chat")
async def clear_history_chat(
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    try:
        current_user, scopes = auth_result
        await ChatbotService.clear_history_chat(current_user)
        return ResponseModel.success(message="Lịch sử chat đã được xóa")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))