from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.dto.chatbot_dto import ChatRequest
from app.services.chatbot_service import ChatbotService
from app.dto.response import ResponseModel

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])

@router.post("/chat")
async def chat_endpoint(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        # If api_key is not provided in request, fetch it from user database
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
        
        # Use user_id as both thread_id and customer_id
        thread_id = str(current_user.id)
        customer_id = str(current_user.id)
        
        response = await ChatbotService.chat_with_bot(
            thread_id=thread_id,
            query=request.query,
            customer_id=customer_id,
            llm_provider=request.llm_provider,
            api_key=api_key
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