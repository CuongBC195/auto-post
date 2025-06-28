from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import uuid
from sqlalchemy.orm import selectinload

from app.models.user_subscription import UserSubscription
from app.models.subscription import Subscription
from app.dto.subscription_dto import SubscriptionCreate, SubscriptionUpdate


class SubscriptionRepository:
    """
    Repository xử lý các thao tác CRUD cho đối tượng UserSubscription.
    """
    
    @staticmethod
    async def create(db: AsyncSession, data: SubscriptionCreate) -> UserSubscription:
        """
        Tạo một gói đăng ký mới cho người dùng.
        
        Args:
            db: Database session
            data: Dữ liệu tạo gói đăng ký người dùng
            
        Returns:
            Đối tượng UserSubscription đã tạo
        """
        # Tạo đối tượng UserSubscription
        db_subscription = UserSubscription(
            user_id=data.user_id,
            subscription_id=data.subscription_id,
            start_date=data.start_date,
            end_date=data.end_date,
            is_active=data.is_active
        )
        
        # Lưu vào database
        db.add(db_subscription)
        await db.commit()
        await db.refresh(db_subscription)
        
        return db_subscription
    
    @staticmethod
    async def get_by_id(db: AsyncSession, user_subscription_id: uuid.UUID) -> Optional[UserSubscription]:
        """
        Lấy thông tin gói đăng ký người dùng bằng ID.
        
        Args:
            db: Database session
            user_subscription_id: ID của gói đăng ký người dùng
            
        Returns:
            Đối tượng UserSubscription hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserSubscription)
            .options(selectinload(UserSubscription.subscription_plan))
            .where(UserSubscription.id == user_subscription_id)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID) -> Optional[UserSubscription]:
        """
        Lấy thông tin gói đăng ký của người dùng.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            
        Returns:
            Đối tượng UserSubscription hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserSubscription)
            .options(selectinload(UserSubscription.subscription_plan))
            .where(UserSubscription.user_id == user_id)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[UserSubscription]:
        """
        Lấy danh sách gói đăng ký người dùng với phân trang.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa
            
        Returns:
            Danh sách các đối tượng UserSubscription
        """
        result = await db.execute(
            select(UserSubscription)
            .options(selectinload(UserSubscription.subscription_plan))
            .offset(skip).limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def update(db: AsyncSession, user_subscription_id: uuid.UUID, data: SubscriptionUpdate) -> Optional[UserSubscription]:
        """
        Cập nhật thông tin gói đăng ký người dùng.
        
        Args:
            db: Database session
            user_subscription_id: ID của gói đăng ký người dùng
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng UserSubscription đã cập nhật hoặc None nếu không tìm thấy
        """
        db_subscription = await SubscriptionRepository.get_user_subscription_by_id(db, user_subscription_id)
        
        if not db_subscription:
            return None
        
        # Cập nhật các trường
        if data.subscription_id is not None:
            db_subscription.subscription_id = data.subscription_id
        if data.end_date is not None:
            db_subscription.end_date = data.end_date
        if data.is_active is not None:
            db_subscription.is_active = data.is_active
        
        # Lưu thay đổi
        await db.commit()
        await db.refresh(db_subscription)
        
        return db_subscription
    
    @staticmethod
    async def delete(db: AsyncSession, user_subscription_id: uuid.UUID) -> bool:
        """
        Xóa gói đăng ký người dùng.
        
        Args:
            db: Database session
            user_subscription_id: ID của gói đăng ký người dùng
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        db_subscription = await SubscriptionRepository.get_user_subscription_by_id(db, user_subscription_id)
        
        if not db_subscription:
            return False
        
        await db.delete(db_subscription)
        await db.commit()
        
        return True

    @staticmethod
    async def get_all_plans(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Subscription]:
        """
        Lấy danh sách tất cả gói cước với phân trang.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa
            
        Returns:
            Danh sách các đối tượng Subscription
        """
        result = await db.execute(
            select(Subscription)
            .offset(skip).limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def get_user_subscription_by_id(db: AsyncSession, user_subscription_id: uuid.UUID) -> Optional[UserSubscription]:
        """
        Lấy thông tin gói đăng ký người dùng bằng ID.
        
        Args:
            db: Database session
            user_subscription_id: ID của gói đăng ký người dùng
            
        Returns:
            Đối tượng UserSubscription hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserSubscription)
            .options(selectinload(UserSubscription.subscription_plan))
            .where(UserSubscription.id == user_subscription_id)
        )
        return result.scalars().first()