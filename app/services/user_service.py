from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
import uuid

from app.dto.user_dto import UserCreate, UserUpdate
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.exceptions.api_exceptions import BadRequestException, NotFoundException
from app.utils.security import verify_password


class UserService:
    """
    Service xử lý các thao tác liên quan đến người dùng.
    """
    
    @staticmethod
    async def register_user(db: AsyncSession, data: UserCreate) -> User:
        """
        Đăng ký người dùng mới.
        
        Args:
            db: Database session
            data: Dữ liệu đăng ký người dùng
            
        Returns:
            Đối tượng User đã tạo
            
        Raises:
            BadRequestException: Nếu email đã tồn tại
        """
        # Kiểm tra email đã tồn tại chưa
        existing_user = await UserRepository.get_by_email(db, data.email)
        if existing_user:
            raise BadRequestException(f"Email {data.email} đã được sử dụng")
        
        # Tạo người dùng mới
        return await UserRepository.create(db, data)
    
    @staticmethod
    async def get_user(db: AsyncSession, user_id: uuid.UUID) -> User:
        """
        Lấy thông tin người dùng.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            
        Returns:
            Đối tượng User
            
        Raises:
            NotFoundException: Nếu không tìm thấy người dùng
        """
        user = await UserRepository.get_by_id(db, user_id)
        if not user:
            raise NotFoundException("Không tìm thấy người dùng")
        
        return user
    
    @staticmethod
    async def update_user(db: AsyncSession, user_id: uuid.UUID, data: UserUpdate) -> User:
        """
        Cập nhật thông tin người dùng.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng User đã cập nhật
            
        Raises:
            NotFoundException: Nếu không tìm thấy người dùng
        """
        updated_user = await UserRepository.update(db, user_id, data)
        if not updated_user:
            raise NotFoundException("Không tìm thấy người dùng")
        
        return updated_user

    @staticmethod
    async def authenticate_user(db: AsyncSession, email: str, password: str) -> Optional[User]:
        """
        Xác thực người dùng bằng email và mật khẩu.
        
        Args:
            db: Database session
            email: Email đăng nhập
            password: Mật khẩu
            
        Returns:
            Đối tượng User nếu xác thực thành công, None nếu thất bại
        """
        # Tìm user theo email
        user = await UserRepository.get_by_email(db, email)
        if not user:
            return None
        
        # Kiểm tra mật khẩu
        if not verify_password(password, user.hashed_password):
            return None
        
        # Kiểm tra tài khoản có bị vô hiệu hóa không
        if not user.is_active:
            return None
            
        return user
