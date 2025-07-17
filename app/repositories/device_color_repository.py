from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
import uuid
from sqlalchemy import func

from app.models.device_color import DeviceColor
from app.models.color import Color
from app.dto.device_color_dto import DeviceColorCreate


class DeviceColorRepository:
    """
    Repository xử lý các thao tác CRUD cho đối tượng DeviceColor.
    """
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 10, search: Optional[str] = None) -> tuple[List[DeviceColor], int]:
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
        from app.models.device_info import DeviceInfo
        
        # Tạo query cơ bản với join để lấy thông tin color và device_info
        query = select(DeviceColor).options(
            joinedload(DeviceColor.color),
            joinedload(DeviceColor.device_info)
        )
        
        # Thêm điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.join(DeviceColor.color).join(DeviceColor.device_info).where(
                (Color.name.ilike(search_term)) | 
                (DeviceInfo.model.ilike(search_term))
            )
        
        # Đếm tổng số bản ghi
        count_query = select(func.count()).select_from(DeviceColor)
        if search:
            search_term = f"%{search}%"
            count_query = count_query.join(DeviceColor.color).join(DeviceColor.device_info).where(
                (Color.name.ilike(search_term)) | 
                (DeviceInfo.model.ilike(search_term))
            )
        
        total = (await db.execute(count_query)).scalar_one()
        
        # Thêm phân trang
        query = query.offset(skip).limit(limit)
        
        # Thực thi query
        result = await db.execute(query)
        device_colors = result.scalars().all()
        
        return device_colors, total
    
    @staticmethod
    async def create(db: AsyncSession, data: DeviceColorCreate) -> DeviceColor:
        """
        Tạo một liên kết giữa thiết bị và màu sắc mới.
        
        Args:
            db: Database session
            data: Dữ liệu để tạo liên kết
            
        Returns:
            DeviceColor: Đối tượng DeviceColor đã được tạo
        """
        device_color = DeviceColor(
            device_info_id=data.device_info_id,
            color_id=data.color_id
        )
        db.add(device_color)
        await db.commit()
        await db.refresh(device_color)
        return device_color
    
    @staticmethod
    async def get_by_id(db: AsyncSession, device_color_id: uuid.UUID) -> Optional[DeviceColor]:
        """
        Lấy thông tin liên kết giữa thiết bị và màu sắc theo ID.
        
        Args:
            db: Database session
            device_color_id: ID của liên kết cần lấy
            
        Returns:
            Optional[DeviceColor]: Đối tượng DeviceColor nếu tìm thấy, None nếu không tìm thấy
        """
        query = select(DeviceColor).where(DeviceColor.id == device_color_id)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> List[DeviceColor]:
        """
        Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các liên kết
            
        Returns:
            List[DeviceColor]: Danh sách các đối tượng DeviceColor
        """
        query = select(DeviceColor).where(DeviceColor.device_info_id == device_info_id)
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_by_device_info_id_with_color(db: AsyncSession, device_info_id: uuid.UUID) -> List[DeviceColor]:
        """
        Lấy tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị kèm thông tin màu sắc.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các liên kết
            
        Returns:
            List[DeviceColor]: Danh sách các đối tượng DeviceColor kèm thông tin màu sắc
        """
        query = select(DeviceColor).options(joinedload(DeviceColor.color)).where(DeviceColor.device_info_id == device_info_id)
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def delete(db: AsyncSession, device_color_id: uuid.UUID) -> bool:
        """
        Xóa một liên kết giữa thiết bị và màu sắc.
        
        Args:
            db: Database session
            device_color_id: ID của liên kết cần xóa
            
        Returns:
            bool: True nếu xóa thành công, False nếu không tìm thấy
        """
        device_color = await DeviceColorRepository.get_by_id(db, device_color_id)
        if not device_color:
            return False
        await db.delete(device_color)
        await db.commit()
        return True
    
    @staticmethod
    async def delete_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> bool:
        """
        Xóa tất cả các liên kết giữa thiết bị và màu sắc theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần xóa các liên kết
            
        Returns:
            bool: True nếu xóa thành công, False nếu không tìm thấy
        """
        device_colors = await DeviceColorRepository.get_by_device_info_id(db, device_info_id)
        if not device_colors:
            return False
        for device_color in device_colors:
            await db.delete(device_color)
        await db.commit()
        return True
    
    @staticmethod
    async def get_colors_by_device_info_id(db: AsyncSession, device_info_id: uuid.UUID) -> List[Color]:
        """
        Lấy tất cả các màu sắc của một thiết bị theo ID của thiết bị.
        
        Args:
            db: Database session
            device_info_id: ID của thiết bị cần lấy các màu sắc
            
        Returns:
            List[Color]: Danh sách các đối tượng Color
        """
        query = select(Color).join(DeviceColor).where(DeviceColor.device_info_id == device_info_id)
        result = await db.execute(query)
        return result.scalars().all()