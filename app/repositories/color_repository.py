from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import uuid

from app.models.color import Color
from app.dto.color_dto import ColorCreate, ColorUpdate
from app.models.device_info import DeviceInfo


class ColorRepository:
    """
    Repository xử lý các thao tác CRUD cho đối tượng Color.
    """
    
    @staticmethod
    async def create(db: AsyncSession, data: ColorCreate) -> Color:
        """
        Tạo một màu sắc mới.
        
        Args:
            db: Database session
            data: Dữ liệu tạo màu sắc
            
        Returns:
            Đối tượng Color đã tạo
        """
        # Tạo đối tượng Color
        db_color = Color(
            name=data.name
        )
        
        # Lưu vào database
        db.add(db_color)
        await db.commit()
        await db.refresh(db_color)
        
        return db_color
    
    @staticmethod
    async def get_by_id(db: AsyncSession, color_id: uuid.UUID) -> Optional[Color]:
        """
        Lấy thông tin màu sắc bằng ID.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            Đối tượng Color hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(Color)
            .where(Color.id == color_id)
        )
        return result.scalars().first()
        
    @staticmethod
    async def get_devices_by_color_id(db: AsyncSession, color_id: uuid.UUID) -> List[DeviceInfo]:
        """
        Lấy danh sách thiết bị theo ID của màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            List[DeviceInfo]: Danh sách các đối tượng DeviceInfo
        """
        from app.models.device_color import DeviceColor
        
        query = select(DeviceInfo).join(
            DeviceColor, DeviceInfo.id == DeviceColor.device_info_id
        ).where(DeviceColor.color_id == color_id)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_by_name(db: AsyncSession, name: str) -> Optional[Color]:
        """
        Lấy thông tin màu sắc bằng tên.
        
        Args:
            db: Database session
            name: Tên màu sắc
            
        Returns:
            Đối tượng Color hoặc None nếu không tìm thấy
        """
        result = await db.execute(select(Color).where(Color.name == name))
        return result.scalars().first()
    
    @staticmethod
    async def update(db: AsyncSession, color_id: uuid.UUID, data: ColorUpdate) -> Optional[Color]:
        """
        Cập nhật thông tin màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng Color đã cập nhật hoặc None nếu không tìm thấy
        """
        db_color = await ColorRepository.get_by_id(db, color_id)
        
        if not db_color:
            return None
        
        # Cập nhật các trường
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_color, key, value)
        
        # Lưu thay đổi
        await db.commit()
        await db.refresh(db_color)
        
        return db_color
    
    @staticmethod
    async def delete(db: AsyncSession, color_id: uuid.UUID) -> bool:
        """
        Xóa màu sắc.
        
        Args:
            db: Database session
            color_id: ID của màu sắc
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        db_color = await ColorRepository.get_by_id(db, color_id)
        
        if not db_color:
            return False
        
        await db.delete(db_color)
        await db.commit()
        
        return True
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None) -> List[Color]:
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
        query = select(Color)
        
        # Thêm điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(Color.name.ilike(search_term))
        
        # Thêm phân trang
        query = query.order_by(Color.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
        
    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None) -> int:
        """
        Đếm tổng số màu sắc phù hợp với điều kiện tìm kiếm.
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm (tùy chọn)
            
        Returns:
            Tổng số màu sắc
        """
        from sqlalchemy import func
        
        query = select(func.count()).select_from(Color)
        
        # Thêm điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(Color.name.ilike(search_term))
        
        result = await db.execute(query)
        return result.scalar_one()