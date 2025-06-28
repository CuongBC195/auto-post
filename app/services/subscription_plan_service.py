from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.models.subscription import Subscription
from app.repositories.subscription_repository import SubscriptionRepository
from app.exceptions.api_exceptions import NotFoundException


class SubscriptionPlanService:
    """Service xử lý các thao tác liên quan đến gói cước (Subscription plans)."""
    
    @staticmethod
    async def get_subscription_plan(db: AsyncSession, subscription_id: uuid.UUID) -> Subscription:
        """Lấy thông tin gói cước bằng ID."""
        subscription = await SubscriptionRepository.get_by_id(db, subscription_id)
        if not subscription:
            raise NotFoundException("Không tìm thấy gói cước")
        
        return subscription
    
    @staticmethod
    async def get_all_subscription_plans(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Subscription]:
        """Lấy danh sách tất cả gói cước."""
        return await SubscriptionRepository.get_all_plans(db, skip, limit) 