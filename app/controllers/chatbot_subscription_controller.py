from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import uuid

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user, get_current_active_superuser
from app.models.user import User
from app.services.chatbot_subscription_service import ChatbotSubscriptionService
from app.dto.chatbot_service_dto import ChatbotServiceCreate, ChatbotServiceRead
from app.dto.chatbot_plan_dto import ChatbotPlanCreate, ChatbotPlanRead
from app.dto.user_chatbot_subscription_dto import UserChatbotSubscriptionCreate, UserChatbotSubscriptionRead
from app.dto.user_api_key_dto import UserApiKeyRead

router = APIRouter(prefix="/chatbot-subscriptions", tags=["Chatbot Subscriptions"])

# --- Public Route ---

@router.get("/plans", response_model=List[ChatbotPlanRead])
async def list_available_chatbot_plans(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """(Public) Lấy danh sách các gói cước chatbot hiện có."""
    return await ChatbotSubscriptionService.list_available_plans(db, skip, limit)

# --- Admin Routes ---

@router.post("/admin/services", response_model=ChatbotServiceRead, status_code=status.HTTP_201_CREATED)
async def create_chatbot_service(
    data: ChatbotServiceCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser)
):
    """(Admin) Tạo một dịch vụ chatbot mới."""
    return await ChatbotSubscriptionService.create_service(db, data)

@router.post("/admin/plans", response_model=ChatbotPlanRead, status_code=status.HTTP_201_CREATED)
async def create_chatbot_plan(
    data: ChatbotPlanCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser)
):
    """(Admin) Tạo một gói cước chatbot mới."""
    return await ChatbotSubscriptionService.create_plan(db, data)

# --- User Routes ---

@router.get("/plans", response_model=List[ChatbotPlanRead])
async def list_available_plans(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy danh sách các gói cước chatbot hiện có."""
    return await ChatbotSubscriptionService.list_available_plans(db, skip, limit)

@router.post("/subscribe", response_model=UserChatbotSubscriptionRead)
async def subscribe_to_plan(
    data: UserChatbotSubscriptionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Đăng ký một gói cước chatbot."""
    return await ChatbotSubscriptionService.subscribe_to_plan(db, current_user, data)

@router.get("/my-subscription", response_model=UserChatbotSubscriptionRead)
async def get_my_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy thông tin gói cước chatbot đang hoạt động của tôi."""
    subscription = await ChatbotSubscriptionService.get_my_active_subscription(db, current_user)
    if not subscription:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy gói cước nào đang hoạt động.")
    return subscription

@router.get("/my-api-key", response_model=UserApiKeyRead)
async def get_my_api_key(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lấy API key của tôi."""
    api_key = await ChatbotSubscriptionService.get_my_api_key(db, current_user)
    if not api_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Không tìm thấy API key. Vui lòng đăng ký gói cước.")
    return api_key

@router.post("/my-api-key/regenerate", response_model=UserApiKeyRead)
async def regenerate_my_api_key(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Tái tạo API key của tôi. Key cũ sẽ bị vô hiệu hóa ngay lập tức."""
    return await ChatbotSubscriptionService.regenerate_my_api_key(db, current_user) 