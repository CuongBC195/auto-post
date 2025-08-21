from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid
from datetime import datetime
from dateutil.relativedelta import relativedelta
from fastapi import HTTPException, status

from app.models.user import User
from app.models.user_chatbot_subscription import UserChatbotSubscription
from app.dto.chatbot_service_dto import ChatbotServiceCreate, ChatbotServiceUpdate
from app.dto.chatbot_plan_dto import ChatbotPlanCreate, ChatbotPlanUpdate
from app.dto.user_chatbot_subscription_dto import UserChatbotSubscriptionCreate
from app.repositories.chatbot_service_repository import ChatbotServiceRepository
from app.repositories.chatbot_plan_repository import ChatbotPlanRepository
from app.repositories.user_chatbot_subscription_repository import UserChatbotSubscriptionRepository
from app.repositories.user_api_key_repository import UserApiKeyRepository
from app.utils.time import get_vn_now


class ChatbotSubscriptionService:

    # --- Admin Services for ChatbotService ---
    @staticmethod
    async def create_service(db: AsyncSession, data: ChatbotServiceCreate):
        return await ChatbotServiceRepository.create_service(db, data)

    @staticmethod
    async def get_all_services(db: AsyncSession, skip: int, limit: int):
        return await ChatbotServiceRepository.get_all_services(db, skip, limit)
    
    # ... (thêm các hàm get, update, delete cho ChatbotService)

    # --- Admin Services for ChatbotPlan ---
    @staticmethod
    async def create_plan(db: AsyncSession, data: ChatbotPlanCreate):
        return await ChatbotPlanRepository.create_plan(db, data)
    
    @staticmethod
    async def get_all_plans(db: AsyncSession, skip: int, limit: int):
        return await ChatbotPlanRepository.get_all_plans(db, skip, limit)

    # ... (thêm các hàm get, update, delete cho ChatbotPlan)


    # --- User-facing Services ---
    @staticmethod
    async def list_available_plans(db: AsyncSession, skip: int, limit: int):
        # Wrapper có thể thêm logic filter các plan active sau này
        return await ChatbotPlanRepository.get_all_plans(db, skip, limit)

    @staticmethod
    async def get_my_active_subscription(db: AsyncSession, current_user: User):
        return await UserChatbotSubscriptionRepository.get_active_subscription_by_user(db, current_user.id)

    @staticmethod
    async def get_my_api_key(db: AsyncSession, current_user: User):
        return await UserApiKeyRepository.get_by_user_id(db, current_user.id)

    @staticmethod
    async def regenerate_my_api_key(db: AsyncSession, current_user: User):
        api_key = await UserApiKeyRepository.regenerate_api_key(db, current_user.id)
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, 
                detail="Không tìm thấy API key để tái tạo. Vui lòng đăng ký gói cước trước."
            )
        return api_key

    @staticmethod
    async def subscribe_to_plan(db: AsyncSession, current_user: User, data: UserChatbotSubscriptionCreate):
        plan = await ChatbotPlanRepository.get_plan(db, data.plan_id)
        if not plan:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gói không tồn tại")

        # 1. Tính toán giá cuối cùng với chiết khấu
        # Logic chiết khấu: 3-5 tháng: 5%, 6-11 tháng: 10%, >=12 tháng: 15%
        discount_rate = 0
        if 3 <= data.months_subscribed <= 5:
            discount_rate = 0.05
        elif 6 <= data.months_subscribed <= 11:
            discount_rate = 0.10
        elif data.months_subscribed >= 12:
            discount_rate = 0.15
        
        total_price_before_discount = plan.monthly_price * data.months_subscribed
        total_discount = total_price_before_discount * discount_rate
        final_price = total_price_before_discount - total_discount

        # 2. Vô hiệu hóa các subscription cũ
        await UserChatbotSubscriptionRepository.deactivate_existing_subscriptions(db, current_user.id)

        # 3. Tạo subscription mới
        start_date = get_vn_now()
        end_date = start_date + relativedelta(months=data.months_subscribed)
        
        new_subscription = UserChatbotSubscription(
            user_id=current_user.id,
            plan_id=data.plan_id,
            start_date=start_date,
            end_date=end_date,
            months_subscribed=data.months_subscribed,
            total_price=final_price,
            is_active=True
        )
        created_subscription = await UserChatbotSubscriptionRepository.create_subscription(db, new_subscription)

        # 4. Tạo hoặc cập nhật API Key với scopes từ plan
        scopes = [service.name for service in plan.services]
        await UserApiKeyRepository.create_or_update_api_key(db, user_id=current_user.id, scopes=scopes)
        
        # 5. Lấy lại subscription với đầy đủ thông tin để trả về response
        full_subscription = await UserChatbotSubscriptionRepository.get_subscription_by_id(db, created_subscription.id)

        return full_subscription 