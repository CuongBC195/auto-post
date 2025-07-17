from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid

from app.models.color import Color
from app.dto.color_dto import ColorCreate, ColorUpdate
from app.repositories.color_repository import ColorRepository
from app.exceptions.api_exceptions import BadRequestException, NotFoundException
from app.models.device_info import DeviceInfo


class ColorService:
    """
    Service xử lý các thao tác liên quan đến màu sắc.
    """
    
    @staticmethod
    async def create_color(db: AsyncSession, data: ColorCreate) -> Color:
        """
        Tạo một màu sắc mới.
        
        Args:
            db: Database session
            data: Dữ liệu tạo màu sắc
            
        Returns:
            Đối tượng Color đã tạo
        """
        # Kiểm tra xem tên màu đã tồn tại chưa
        existing_color = await ColorRepository.get_by_name(db, data.name)
        if existing_color:
            raise BadRequestException(f"Màu '{data.name}' đã tồn tại")
        
        return await ColorRepository.create(db, data)
    
    @staticmethod
    async def get_color(db: AsyncSession, color_id: uuid.UUID) -> Color:
        """
        Lấy thông tin màu sắc bằng ID.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            Đối tượng Color
        """
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException("Không tìm thấy màu sắc")
        return color
        
    @staticmethod
    async def get_devices_by_color_id(db: AsyncSession, color_id: uuid.UUID) -> List[DeviceInfo]:
        """
        Lấy danh sách thiết bị theo ID của màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            List[DeviceInfo]: Danh sách các đối tượng DeviceInfo
            
        Raises:
            NotFoundException: Nếu không tìm thấy màu sắc
        """
        # Kiểm tra màu sắc tồn tại
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException(f"Không tìm thấy màu sắc với ID: {color_id}")
            
        return await ColorRepository.get_devices_by_color_id(db, color_id)
    
    @staticmethod
    async def update_color(db: AsyncSession, color_id: uuid.UUID, data: ColorUpdate) -> Color:
        """
        Cập nhật thông tin màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng Color đã cập nhật
        """
        # Kiểm tra xem màu sắc có tồn tại không
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException("Không tìm thấy màu sắc")
        
        # Kiểm tra xem tên màu mới đã tồn tại chưa (nếu có thay đổi tên)
        if data.name is not None and data.name != color.name:
            existing_color = await ColorRepository.get_by_name(db, data.name)
            if existing_color:
                raise BadRequestException(f"Màu '{data.name}' đã tồn tại")
        
        updated_color = await ColorRepository.update(db, color_id, data)
        return updated_color
    
    @staticmethod
    async def delete_color(db: AsyncSession, color_id: uuid.UUID) -> bool:
        """
        Xóa màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            True nếu xóa thành công
        """
        # Kiểm tra xem màu sắc có tồn tại không
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException("Không tìm thấy màu sắc")
        
        success = await ColorRepository.delete(db, color_id)
        if not success:
            raise BadRequestException("Không thể xóa màu sắc")
        
        return True
    
    @staticmethod
    async def get_all_colors(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None) -> List[Color]:
        """
        Lấy danh sách màu sắc với phân trang và tìm kiếm.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm (tùy chọn)
            
        Returns:
            Danh sách các đối tượng Color
        """
        return await ColorRepository.get_all(db, skip, limit, search)
        
    @staticmethod
    async def count_colors(db: AsyncSession, search: Optional[str] = None) -> int:
        """
        Đếm tổng số màu sắc phù hợp với điều kiện tìm kiếm.
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm (tùy chọn)
            
        Returns:
            Tổng số màu sắc
        """
        return await ColorRepository.count_all(db, search)