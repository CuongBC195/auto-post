from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid
from app.models.subscription import Subscription
from app.dto.user_dto import UserCreate, UserUpdate
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.exceptions.api_exceptions import BadRequestException, NotFoundException
from app.utils.security import verify_password
from app.utils.crypto import token_encryption

class UserService:
    """
    Service xử lý các thao tác liên quan đến người dùng.
    """
    
    @staticmethod
    async def register_user(db: AsyncSession, data: UserCreate) -> User:
        # Lấy thông tin gói đăng ký đã chọn
        subscription_plan = await db.get(Subscription, data.subscription_id)
        if not subscription_plan:
            # Xử lý rollback nếu cần, hoặc để transaction tự rollback
            raise BadRequestException("Gói đăng ký không hợp lệ")
        # 1. Tạo người dùng mới
        new_user = await UserRepository.create(db, data)

        # 2. Tạo bản ghi user_subscription
        from app.repositories.subscription_repository import SubscriptionRepository
        from app.dto.subscription_dto import SubscriptionCreate as UserSubscriptionCreate
        from datetime import datetime, timedelta

        # Tính ngày hết hạn
        end_date = datetime.utcnow() + timedelta(days=subscription_plan.duration_days)

        user_sub_data = UserSubscriptionCreate(
            user_id=new_user.id,
            subscription_id=data.subscription_id,
            start_date=datetime.utcnow(),
            end_date=end_date,
            is_active=False
        )
        await SubscriptionRepository.create(db, user_sub_data)

        return new_user
    
    @staticmethod
    async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        return user
    
    @staticmethod
    async def update_user(db: AsyncSession, user_id: uuid.UUID, data: UserUpdate) -> User:
        db_user = await UserRepository.get_by_id(db, user_id)
        if not db_user:
            raise NotFoundException("Không tìm thấy người dùng")

        update_data = data.dict(exclude_unset=True)
        if 'full_name' in update_data:
            db_user.full_name = update_data['full_name']
        if 'is_active' in update_data:
            db_user.is_active = update_data['is_active']
        if 'custom_system_prompt' in update_data:
            db_user.custom_system_prompt = update_data['custom_system_prompt']
        if 'role' in update_data:
            db_user.role = update_data['role']

        await db.commit()
        await db.refresh(db_user)
        return db_user

    @staticmethod
    async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
        user = await UserRepository.get_by_email(db, email)
        if not user or not verify_password(password, user.hashed_password) or not user.is_active:
            return None
        return user

    @staticmethod
    async def update_system_prompt(db: AsyncSession, user_id: uuid.UUID, prompt: Optional[str]) -> User:
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        user.custom_system_prompt = prompt
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def update_api_keys(db: AsyncSession, user_id: uuid.UUID, gemini_key: Optional[str], openai_key: Optional[str]) -> dict:
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        if gemini_key is not None:
            user.gemini_api_key = token_encryption.encrypt(gemini_key)
        if openai_key is not None:
            user.openai_api_key = token_encryption.encrypt(openai_key)
        await db.commit()
        await db.refresh(user)
        return {
            "gemini_api_key": gemini_key,
            "openai_api_key": openai_key
        }

    @staticmethod
    async def get_all_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[User]:
        return await UserRepository.get_all(db, skip, limit)

    @staticmethod
    async def delete_user(db: AsyncSession, user_id: uuid.UUID) -> bool:
        return await UserRepository.delete(db, user_id)

    @staticmethod
    async def get_api_keys(db: AsyncSession, user_id: uuid.UUID) -> dict:
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        return {
            "gemini_api_key": token_encryption.decrypt(user.gemini_api_key) if user.gemini_api_key else None,
            "openai_api_key": token_encryption.decrypt(user.openai_api_key) if user.openai_api_key else None
        }

    @staticmethod
    async def delete_api_keys(db: AsyncSession, user_id: uuid.UUID, gemini_key: Optional[bool], openai_key: Optional[bool]) -> dict:
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        if gemini_key:
            user.gemini_api_key = None
        if openai_key:
            user.openai_api_key = None
        await db.commit()
        await db.refresh(user)
        return {
            "gemini_api_key": None if gemini_key else (token_encryption.decrypt(user.gemini_api_key) if user.gemini_api_key else None),
            "openai_api_key": None if openai_key else (token_encryption.decrypt(user.openai_api_key) if user.openai_api_key else None)
        }