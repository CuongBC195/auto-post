from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User
from app.dto.chatbot_dto import ChatRequest
from app.services.chatbot_service import ChatbotService
from app.dto.response import ResponseModel

router = APIRouter(prefix="/chatbot", tags=["Chatbot"])

@router.post("/chat")
async def chat_endpoint(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        response = await ChatbotService.chat_with_bot(
            thread_id=str(current_user.id),
            query=request.query,
            customer_id=str(current_user.id)
        )
        return ResponseModel.success(data=response, message="Chatbot response")
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        ) 