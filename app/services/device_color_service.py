from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.repositories.device_color_repository import DeviceColorRepository
from app.repositories.device_info_repository import DeviceInfoRepository
from app.repositories.color_repository import ColorRepository
from app.dto.device_color_dto import DeviceColorCreate, DeviceColorRead, DeviceColorWithColorRead
from app.models.device_color import DeviceColor
from app.models.color import Color
from app.exceptions.not_found_exception import NotFoundException


class DeviceColorService:
    """
    Service xử lý logic nghiệp vụ cho đối tượng DeviceColor.
    """
    
    @staticmethod
    async def get_all_device_colors(db: AsyncSession, skip: int = 0, limit: int = 10, search: Optional[str] = None) -> tuple[List[DeviceColor], int]:
        """
        Lấy tất cả các liên kết giữa thiết bị và màu sắc với phân trang và tìm kiếm.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi lấy ra
            search: Từ khóa tìm kiếm (tìm theo tên thiết bị hoặc tên màu sắc)
            
        Returns:
            Tuple[List[DeviceColor], int]: Danh sách các đối tượng DeviceColor và tổng số bản ghi
        """
        return await DeviceColorRepository.get_all(db, skip, limit, search)
    
    @staticmethod
    async def create_device_color(db: AsyncSession, data: DeviceColorCreate) -> DeviceColor:
        """
        Tạo một liên kết giữa thiết bị và màu sắc mới.
        
        Args:
            db: Database session
            data: Dữ liệu để tạo liên kết
            
        Returns:
            DeviceColor: Đối tượng DeviceColor đã được tạo
        
        Raises:
            NotFoundException: Nếu không tìm thấy thiết bị hoặc màu sắc
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, data.device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {data.device_info_id}")
        
        # Kiểm tra màu sắc tồn tại
        color = await ColorRepository.get_by_id(db, data.color_id)
        if not color:
            raise NotFoundException(f"Không tìm thấy màu sắc với ID: {data.color_id}")
        
        return await DeviceColorRepository.create(db, data)
    
    @staticmethod
    async def get_device_color(db: AsyncSession, device_color_id: uuid.UUID) -> DeviceColor:
        """
        Lấy thông tin liên kết giữa thiết bị và màu sắc theo ID.
        
        Args:
            db: Database session
            device_color_id: ID của liên kết cần lấy
            
        Returns:
            DeviceColor: Đối tượng DeviceColor
        
        Raises:
            NotFoundException: Nếu không tìm thấy liên kết
        """
        device_color = await DeviceColorRepository.get_by_id(db, device_color_id)
        if not device_color:
            raise NotFoundException(f"Không tìm thấy liên kết với ID: {device_color_id}")
        return device_color
    
    @staticmethod
    async def get_device_colors_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> List[DeviceColor]:
        """
        Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các liên kết
            
        Returns:
            List[DeviceColor]: Danh sách các đối tượng DeviceColor
        
        Raises:
            NotFoundException: Nếu không tìm thấy thiết bị
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceColorRepository.get_by_device_info_id(db, device_info_id)
    
    @staticmethod
    async def get_device_colors_with_color_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> List[DeviceColor]:
        """
        Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị kèm thông tin màu sắc.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các liên kết
            
        Returns:
            List[DeviceColor]: Danh sách các đối tượng DeviceColor kèm thông tin màu sắc
        
        Raises:
            NotFoundException: Nếu không tìm thấy thiết bị
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceColorRepository.get_by_device_info_id_with_color(db, device_info_id)
    
    @staticmethod
    async def delete_device_color(db: AsyncSession, device_color_id: uuid.UUID) -> bool:
        """
        Xóa một liên kết giữa thiết bị và màu sắc.
        
        Args:
            db: Database session
            device_color_id: ID của liên kết cần xóa
            
        Returns:
            bool: True nếu xóa thành công
        
        Raises:
            NotFoundException: Nếu không tìm thấy liên kết
        """
        result = await DeviceColorRepository.delete(db, device_color_id)
        if not result:
            raise NotFoundException(f"Không tìm thấy liên kết với ID: {device_color_id}")
        return True
    
    @staticmethod
    async def delete_device_colors_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> bool:
        """
        Xóa tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần xóa các liên kết
            
        Returns:
            bool: True nếu xóa thành công
        
        Raises:
            NotFoundException: Nếu không tìm thấy thiết bị
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceColorRepository.delete_by_device_info_id(db, device_info_id)
    
    @staticmethod
    async def get_colors_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> List[Color]:
        """
        Lấy tất cả các màu sắc của một thiết bị theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các màu sắc
            
        Returns:
            List[Color]: Danh sách các đối tượng Color
        
        Raises:
            NotFoundException: Nếu không tìm thấy thiết bị
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceColorRepository.get_colors_by_device_info_id(db, device_info_id)