from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import httpx
import logging
from pydantic import BaseModel

from app.database.database import get_db
from app.middlewares.api_key_middleware import get_user_for_chatbot
from app.models.user import User
from app.dto.response import ResponseModel
from app.configs.settings import settings

logger = logging.getLogger(__name__)

router = APIRouter(tags=["FAQ Mobile"])

# Pydantic models for FAQ data
class FaqCreate(BaseModel):
    question: str
    answer: str

class FaqRow(BaseModel):
    faq_id: str
    question: str
    answer: str
    customer_id: str

@router.get("/mobile-faqs")
async def get_all_faqs(
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    """Lấy tất cả các cặp FAQ của một khách hàng từ ChatbotMobile API."""
    try:
        current_user, scopes = auth_result
        customer_id = str(current_user.id)
        
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{settings.CHATBOT_API_BASE_URL}/faqs/{customer_id}")
            
            if response.status_code == 200:
                faqs = response.json()
                return ResponseModel.success(
                    data=faqs,
                    message=f"Lấy thành công {len(faqs)} FAQs cho khách hàng '{customer_id}'"
                )
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Lỗi từ ChatbotMobile API: {response.text}"
                )
                
    except httpx.RequestError as e:
        logger.error(f"Request error when calling ChatbotMobile API: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến ChatbotMobile API"
        )
    except Exception as e:
        logger.error(f"Error in get_all_faqs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.post("/mobile-faq")
async def add_faq(
    faq_data: FaqCreate,
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    """Thêm mới một cặp FAQ thông qua ChatbotMobile API."""
    try:
        current_user, scopes = auth_result
        customer_id = str(current_user.id)
        
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{settings.CHATBOT_API_BASE_URL}/faq/{customer_id}",
                json=faq_data.model_dump()
            )
            
            if response.status_code == 200:
                result = response.json()
                return ResponseModel.success(
                    data=result,
                    message="FAQ đã được thêm thành công"
                )
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Lỗi từ ChatbotMobile API: {response.text}"
                )
                
    except httpx.RequestError as e:
        logger.error(f"Request error when calling ChatbotMobile API: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến ChatbotMobile API"
        )
    except Exception as e:
        logger.error(f"Error in add_faq: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.put("/mobile-faq/{faq_id}")
async def update_faq(
    faq_id: str,
    faq_data: FaqCreate,
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    """Cập nhật một cặp FAQ thông qua ChatbotMobile API."""
    try:
        current_user, scopes = auth_result
        customer_id = str(current_user.id)
        
        async with httpx.AsyncClient() as client:
            response = await client.put(
                f"{settings.CHATBOT_API_BASE_URL}/faq/{customer_id}/{faq_id}",
                json=faq_data.model_dump()
            )
            
            if response.status_code == 200:
                result = response.json()
                return ResponseModel.success(
                    data=result,
                    message="FAQ đã được cập nhật thành công"
                )
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Lỗi từ ChatbotMobile API: {response.text}"
                )
                
    except httpx.RequestError as e:
        logger.error(f"Request error when calling ChatbotMobile API: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến ChatbotMobile API"
        )
    except Exception as e:
        logger.error(f"Error in update_faq: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.delete("/mobile-faq/{faq_id}")
async def delete_faq(
    faq_id: str,
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    """Xóa một cặp FAQ thông qua ChatbotMobile API."""
    try:
        current_user, scopes = auth_result
        customer_id = str(current_user.id)
        
        async with httpx.AsyncClient() as client:
            response = await client.delete(f"{settings.CHATBOT_API_BASE_URL}/faq/{customer_id}/{faq_id}")
            
            if response.status_code == 200:
                result = response.json()
                return ResponseModel.success(
                    data=result,
                    message="FAQ đã được xóa thành công"
                )
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Lỗi từ ChatbotMobile API: {response.text}"
                )
                
    except httpx.RequestError as e:
        logger.error(f"Request error when calling ChatbotMobile API: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến ChatbotMobile API"
        )
    except Exception as e:
        logger.error(f"Error in delete_faq: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )

@router.delete("/mobile-faqs")
async def delete_all_faqs(
    db: AsyncSession = Depends(get_db),
    auth_result: tuple[User, list[str]] = Depends(get_user_for_chatbot)
):
    """Xóa TẤT CẢ các cặp FAQ của một khách hàng thông qua ChatbotMobile API."""
    try:
        current_user, scopes = auth_result
        customer_id = str(current_user.id)
        
        async with httpx.AsyncClient() as client:
            response = await client.delete(f"{settings.CHATBOT_API_BASE_URL}/faqs/{customer_id}")
            
            if response.status_code == 200:
                result = response.json()
                return ResponseModel.success(
                    data=result,
                    message=f"Đã xóa thành công tất cả FAQs cho khách hàng '{customer_id}'"
                )
            else:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=f"Lỗi từ ChatbotMobile API: {response.text}"
                )
                
    except httpx.RequestError as e:
        logger.error(f"Request error when calling ChatbotMobile API: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến ChatbotMobile API"
        )
    except Exception as e:
        logger.error(f"Error in delete_all_faqs: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
