from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List
import uuid
from fastapi import HTTPException, status

from app.models.device_info import DeviceInfo
from app.models.color import Color
from app.models.device_storage import DeviceStorage
from app.dto.device_info_dto import DeviceInfoCreate, DeviceInfoUpdate
from app.repositories.device_info_repository import DeviceInfoRepository
from app.repositories.color_repository import ColorRepository
from app.repositories.device_color_repository import DeviceColorRepository
from app.repositories.device_storage_repository import DeviceStorageRepository
from app.dto.device_color_dto import DeviceColorCreate
from app.dto.device_storage_dto import DeviceStorageCreate
from app.exceptions.api_exceptions import BadRequestException, NotFoundException
  

class DeviceInfoService:
    """
    Service xử lý các thao tác liên quan đến thông tin máy.
    """
    
    @staticmethod
    async def create_device_info(db: AsyncSession, data: DeviceInfoCreate, is_admin: bool = False, current_user = None) -> DeviceInfo:
        """
        Tạo một thông tin máy mới.
        
        Args:
            db: Database session
            data: Dữ liệu tạo thông tin máy
            is_admin: Xác định người tạo có phải là admin hay không
            current_user: Người dùng hiện tại
            
        Returns:
            Đối tượng DeviceInfo đã tạo
        """
        # Nếu là admin, kiểm tra xem model đã tồn tại chưa (tránh trùng lặp thiết bị mặc định)
        # Nếu là người dùng thường, cho phép tạo thiết bị riêng của họ
        if is_admin:
            existing_device_info = await DeviceInfoRepository.get_by_model(db, data.model)
            if existing_device_info:
                raise BadRequestException(f"Model '{data.model}' đã tồn tại")
            # Thiết bị mặc định do admin tạo không có user_id
            data.user_id = None
        else:
            # Thiết bị do người dùng tạo có user_id
            if current_user:
                data.user_id = current_user.id
        
        # Tạo thiết bị mới
        return await DeviceInfoRepository.create(db, data)
    
    @staticmethod
    async def get_device_info(db: AsyncSession, device_info_id: uuid.UUID) -> DeviceInfo:
        """
        Lấy thông tin máy bằng ID.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            
        Returns:
            Đối tượng DeviceInfo
        """
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException("Không tìm thấy thông tin máy")
        return device_info
    
    @staticmethod
    async def update_device_info(db: AsyncSession, device_info_id: uuid.UUID, data: DeviceInfoUpdate, current_user) -> DeviceInfo:
        """
        Cập nhật thông tin máy.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            data: Dữ liệu cập nhật
            current_user: Người dùng hiện tại
            
        Returns:
            Đối tượng DeviceInfo đã cập nhật
        """
        # Kiểm tra xem thông tin máy có tồn tại không
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException("Không tìm thấy thông tin máy")
        
        # Kiểm tra quyền: admin có thể cập nhật bất kỳ thiết bị nào
        # Người dùng thông thường chỉ có thể cập nhật thiết bị do họ tạo
        if not current_user.is_admin:
            # Kiểm tra xem thiết bị có thuộc về người dùng không
            if device_info.user_id != current_user.id:
                # Nếu thiết bị không có user_id (thiết bị mặc định) hoặc thuộc về người dùng khác
                if device_info.user_id is None:
                    # Thiết bị mặc định do admin tạo, người dùng không thể cập nhật
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Không có quyền cập nhật thiết bị mặc định của hệ thống"
                    )
                else:
                    # Thiết bị thuộc về người dùng khác
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Không có quyền cập nhật thiết bị của người dùng khác"
                    )
        
        # Kiểm tra xem model mới đã tồn tại chưa (nếu có thay đổi model)
        if data.model is not None and data.model != device_info.model:
            existing_device_info = await DeviceInfoRepository.get_by_model(db, data.model)
            if existing_device_info:
                raise BadRequestException(f"Model '{data.model}' đã tồn tại")
        
        updated_device_info = await DeviceInfoRepository.update(db, device_info_id, data)
        return updated_device_info
    
    @staticmethod
    async def delete_device_info(db: AsyncSession, device_info_id: uuid.UUID, current_user) -> bool:
        """
        Xóa thông tin máy.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            current_user: Người dùng hiện tại
            
        Returns:
            True nếu xóa thành công
        """
        # Kiểm tra xem thông tin máy có tồn tại không
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException("Không tìm thấy thông tin máy")
        
        # Kiểm tra quyền: admin có thể xóa bất kỳ thiết bị nào
        # Người dùng thông thường chỉ có thể xóa thiết bị do họ tạo
        if not current_user.is_admin:
            # Kiểm tra xem thiết bị có thuộc về người dùng không
            if device_info.user_id != current_user.id:
                # Nếu thiết bị không có user_id (thiết bị mặc định) hoặc thuộc về người dùng khác
                if device_info.user_id is None:
                    # Thiết bị mặc định do admin tạo, người dùng không thể xóa
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Không có quyền xóa thiết bị mặc định của hệ thống"
                    )
                else:
                    # Thiết bị thuộc về người dùng khác
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Không có quyền xóa thiết bị của người dùng khác"
                    )
        
        # Xóa tất cả các liên kết màu sắc của thiết bị này
        await DeviceColorRepository.delete_by_device_info_id(db, device_info_id)
        
        # Xóa tất cả các tùy chọn dung lượng của thiết bị này
        await DeviceStorageRepository.delete_by_device_info_id(db, device_info_id)
        
        success = await DeviceInfoRepository.delete(db, device_info_id)
        if not success:
            raise BadRequestException("Không thể xóa thông tin máy")
        
        return True
    
    @staticmethod
    async def get_all_device_infos(db: AsyncSession, skip: int = 0, limit: int = 100, current_user = None, search: str = None, brand: str = None) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy với phân trang và tìm kiếm.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            current_user: Người dùng hiện tại
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        # Nếu là admin, lấy tất cả thiết bị
        if current_user and current_user.is_admin:
            return await DeviceInfoRepository.get_all(db, skip, limit, search, brand)
        
        # Nếu là người dùng thường, chỉ lấy thiết bị mặc định (user_id=None) và thiết bị của họ
        if current_user:
            return await DeviceInfoRepository.get_all_for_user(db, current_user.id, skip, limit, search, brand)
        
        # Nếu không có người dùng, chỉ lấy thiết bị mặc định
        return await DeviceInfoRepository.get_default_devices(db, skip, limit, search, brand)
        
    @staticmethod
    async def count_device_infos(db: AsyncSession, current_user = None, search: str = None, brand: str = None) -> int:
        """
        Đếm tổng số thông tin máy.
        
        Args:
            db: Database session
            current_user: Người dùng hiện tại
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Tổng số bản ghi
        """
        # Nếu là admin, đếm tất cả thiết bị
        if current_user and current_user.is_admin:
            return await DeviceInfoRepository.count_all(db, search, brand)
        
        # Nếu là người dùng thường, chỉ đếm thiết bị mặc định (user_id=None) và thiết bị của họ
        if current_user:
            return await DeviceInfoRepository.count_all_for_user(db, current_user.id, search, brand)
        
        # Nếu không có người dùng, chỉ đếm thiết bị mặc định
        return await DeviceInfoRepository.count_default_devices(db, search, brand)
    
    @staticmethod
    async def get_device_infos_by_user_id(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: str = None, brand: str = None) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy của một người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        return await DeviceInfoRepository.get_by_user_id(db, user_id, skip, limit, search, brand)
    
    @staticmethod
    async def add_color_to_device(db: AsyncSession, device_info_id: uuid.UUID, color_id: uuid.UUID) -> bool:
        """
        Thêm một màu sắc cho thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            color_id: ID của màu sắc
            
        Returns:
            True nếu thêm thành công
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        # Kiểm tra màu sắc tồn tại
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException(f"Không tìm thấy màu sắc với ID: {color_id}")
        
        # Kiểm tra xem đã có liên kết này chưa
        device_colors = await DeviceColorRepository.get_by_device_info_id(db, device_info_id)
        for device_color in device_colors:
            if device_color.color_id == color_id:
                return True  # Đã có liên kết này rồi
        
        # Tạo liên kết mới
        data = DeviceColorCreate(
            device_info_id=device_info_id,
            color_id=color_id
        )
        await DeviceColorRepository.create(db, data)
        return True
    
    @staticmethod
    async def remove_color_from_device(db: AsyncSession, device_info_id: uuid.UUID, color_id: uuid.UUID) -> bool:
        """
        Xóa một màu sắc khỏi thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            color_id: ID của màu sắc
            
        Returns:
            True nếu xóa thành công
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        # Kiểm tra màu sắc tồn tại
        color = await ColorRepository.get_by_id(db, color_id)
        if not color:
            raise NotFoundException(f"Không tìm thấy màu sắc với ID: {color_id}")
        
        # Tìm liên kết cần xóa
        device_colors = await DeviceColorRepository.get_by_device_info_id(db, device_info_id)
        for device_color in device_colors:
            if device_color.color_id == color_id:
                await DeviceColorRepository.delete(db, device_color.id)
                return True
        
        # Không tìm thấy liên kết
        return False
    
    @staticmethod
    async def get_device_colors(db: AsyncSession, device_info_id: uuid.UUID) -> List[Color]:
        """
        Lấy danh sách màu sắc của một thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            
        Returns:
            Danh sách các đối tượng Color
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceColorRepository.get_colors_by_device_info_id(db, device_info_id)
    
    @staticmethod
    async def add_storage_to_device(db: AsyncSession, device_info_id: uuid.UUID, capacity: int) -> DeviceStorage:
        """
        Thêm một tùy chọn dung lượng cho thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            capacity: Dung lượng (GB)
            
        Returns:
            Đối tượng DeviceStorage đã tạo
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        # Kiểm tra xem đã có dung lượng này cho thiết bị chưa
        existing_storage = await DeviceStorageRepository.get_by_device_info_id_and_capacity(db, device_info_id, capacity)
        if existing_storage:
            return existing_storage  # Đã có dung lượng này rồi
        
        # Tạo dung lượng mới cho thiết bị
        data = DeviceStorageCreate(
            device_info_id=device_info_id,
            capacity=capacity
        )
        return await DeviceStorageRepository.create(db, data)
    
    @staticmethod
    async def remove_storage_from_device(db: AsyncSession, device_info_id: uuid.UUID, storage_id: uuid.UUID) -> bool:
        """
        Xóa một tùy chọn dung lượng khỏi thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            storage_id: ID của dung lượng
            
        Returns:
            True nếu xóa thành công
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        # Kiểm tra dung lượng tồn tại và thuộc về thiết bị này
        device_storage = await DeviceStorageRepository.get_by_id(db, storage_id)
        if not device_storage:
            raise NotFoundException(f"Không tìm thấy dung lượng với ID: {storage_id}")
        
        if device_storage.device_info_id != device_info_id:
            raise BadRequestException(f"Dung lượng này không thuộc về thiết bị với ID: {device_info_id}")
        
        # Xóa dung lượng
        success = await DeviceStorageRepository.delete(db, storage_id)
        if not success:
            raise BadRequestException("Không thể xóa dung lượng")
        
        return True
    
    @staticmethod
    async def get_device_storages(db: AsyncSession, device_info_id: uuid.UUID) -> List[DeviceStorage]:
        """
        Lấy danh sách dung lượng của một thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị
            
        Returns:
            Danh sách các đối tượng DeviceStorage
        """
        # Kiểm tra thiết bị tồn tại
        device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        if not device_info:
            raise NotFoundException(f"Không tìm thấy thiết bị với ID: {device_info_id}")
        
        return await DeviceStorageRepository.get_by_device_info_id(db, device_info_id)