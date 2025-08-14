from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, func, distinct
from typing import Optional, List
import uuid

from app.models.device_info import DeviceInfo
from app.dto.device_info_dto import DeviceInfoCreate, DeviceInfoUpdate


class DeviceInfoRepository:
    """
    Repository xử lý các thao tác CRUD cho đối tượng DeviceInfo.
    """
    
    @staticmethod
    async def create(db: AsyncSession, data: DeviceInfoCreate) -> DeviceInfo:
        """
        Tạo một thông tin máy mới.
        
        Args:
            db: Database session
            data: Dữ liệu tạo thông tin máy
            
        Returns:
            Đối tượng DeviceInfo đã tạo
        """
        # Tạo đối tượng DeviceInfo
        db_device_info = DeviceInfo(**data.dict())
        
        # Lưu vào database
        db.add(db_device_info)
        await db.commit()
        await db.refresh(db_device_info)
        
        return db_device_info
    
    @staticmethod
    async def get_by_id(db: AsyncSession, device_info_id: uuid.UUID, user_id: Optional[uuid.UUID] = None) -> Optional[DeviceInfo]:
        """
        Lấy thông tin máy bằng ID.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            user_id: ID của người dùng (nếu None thì lấy thiết bị có user_id = null)
            
        Returns:
            Đối tượng DeviceInfo hoặc None nếu không tìm thấy
        """
        if user_id is not None:
            # Lấy thiết bị theo user_id cụ thể hoặc user_id = null
            result = await db.execute(
                select(DeviceInfo)
                .where(DeviceInfo.id == device_info_id)
                .where(or_(DeviceInfo.user_id == user_id, DeviceInfo.user_id.is_(None)))
            )
        else:
            # Lấy tất cả thiết bị (không filter theo user_id)
            result = await db.execute(
                select(DeviceInfo)
                .where(DeviceInfo.id == device_info_id)
            )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_model(db: AsyncSession, model: str) -> Optional[DeviceInfo]:
        """
        Lấy thông tin máy bằng tên model.
        
        Args:
            db: Database session
            model: Tên model của thiết bị
            
        Returns:
            Đối tượng DeviceInfo hoặc None nếu không tìm thấy
        """
        query = select(DeviceInfo).where(DeviceInfo.model == model)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_model_and_user(db: AsyncSession, model: str, user_id: uuid.UUID) -> Optional[DeviceInfo]:
        """
        Lấy thông tin máy bằng tên model và user_id.
        """
        query = select(DeviceInfo).where(
            DeviceInfo.model == model,
            or_(DeviceInfo.user_id == user_id, DeviceInfo.user_id.is_(None))
        )
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def update(db: AsyncSession, device_info_id: uuid.UUID, data: DeviceInfoUpdate) -> Optional[DeviceInfo]:
        """
        Cập nhật thông tin máy.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng DeviceInfo đã cập nhật hoặc None nếu không tìm thấy
        """
        db_device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        
        if not db_device_info:
            return None
        
        # Cập nhật các trường
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_device_info, key, value)
        
        # Lưu thay đổi
        await db.commit()
        await db.refresh(db_device_info)
        
        return db_device_info
    
    @staticmethod
    async def delete(db: AsyncSession, device_info_id: uuid.UUID) -> bool:
        """
        Xóa thông tin máy.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        db_device_info = await DeviceInfoRepository.get_by_id(db, device_info_id)
        
        if not db_device_info:
            return False
        
        await db.delete(db_device_info)
        await db.commit()
        
        return True
    
    @staticmethod
    async def get_all(
        db: AsyncSession, 
        skip: int = 0, 
        limit: int = 100, 
        search: Optional[str] = None,
        brand: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = "desc"
    ) -> List[DeviceInfo]:
        query = select(DeviceInfo)
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        
        if brand:
            query = query.where(DeviceInfo.brand == brand)
            
        # Sắp xếp
        if sort_by and hasattr(DeviceInfo, sort_by):
            column = getattr(DeviceInfo, sort_by)
            if sort_order == "asc":
                query = query.order_by(column.asc())
            else:
                query = query.order_by(column.desc())
        else:
            # Mặc định sắp xếp theo thời gian cập nhật mới nhất
            query = query.order_by(DeviceInfo.updated_at.desc(), DeviceInfo.created_at.desc())

        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: Optional[str] = None) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy của một người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        query = select(DeviceInfo).where(DeviceInfo.user_id == user_id)
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        
        # Sắp xếp theo thời gian cập nhật mới nhất, sau đó theo thời gian tạo
        query = query.order_by(DeviceInfo.updated_at.desc(), DeviceInfo.created_at.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_default_devices(
        db: AsyncSession, 
        skip: int = 0, 
        limit: int = 100, 
        search: Optional[str] = None,
        brand: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = "desc"
    ) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy mặc định (không có user_id).
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        query = select(DeviceInfo).where(DeviceInfo.user_id == None)
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
            
        if brand:
            query = query.where(DeviceInfo.brand == brand)

        # Sắp xếp
        if sort_by and hasattr(DeviceInfo, sort_by):
            column = getattr(DeviceInfo, sort_by)
            if sort_order == "asc":
                query = query.order_by(column.asc())
            else:
                query = query.order_by(column.desc())
        else:
            # Mặc định sắp xếp theo thời gian cập nhật mới nhất
            query = query.order_by(DeviceInfo.updated_at.desc())

        query = query.offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_all_for_user(
        db: AsyncSession, 
        user_id: uuid.UUID, 
        skip: int = 0, 
        limit: int = 100, 
        search: Optional[str] = None,
        brand: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = "desc"
    ) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy mặc định và của người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        
        query = select(DeviceInfo).where(or_(DeviceInfo.user_id == None, DeviceInfo.user_id == user_id))
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
            
        if brand:
            query = query.where(DeviceInfo.brand == brand)

        # Sắp xếp
        if sort_by and hasattr(DeviceInfo, sort_by):
            column = getattr(DeviceInfo, sort_by)
            if sort_order == "asc":
                query = query.order_by(column.asc())
            else:
                query = query.order_by(column.desc())
        else:
            # Mặc định sắp xếp theo thời gian cập nhật mới nhất
            query = query.order_by(DeviceInfo.updated_at.desc())

        query = query.offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
        
    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, brand: Optional[str] = None) -> int:
        """
        Đếm tổng số thông tin máy.
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm
            
        Returns:
            Tổng số bản ghi
        """
        query = select(func.count(DeviceInfo.id))
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        if brand:
            query = query.where(DeviceInfo.brand == brand)
        
        result = await db.execute(query)
        return result.scalar_one()
    
    @staticmethod
    async def count_by_user_id(db: AsyncSession, user_id: uuid.UUID, search: Optional[str] = None) -> int:
        """
        Đếm tổng số thông tin máy của một người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            search: Từ khóa tìm kiếm
            
        Returns:
            Tổng số bản ghi
        """
        from sqlalchemy import func
        
        query = select(func.count(DeviceInfo.id)).select_from(DeviceInfo).where(DeviceInfo.user_id == user_id)
        
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        
        result = await db.execute(query)
        return result.scalar_one()
    
    @staticmethod
    async def count_default_devices(db: AsyncSession, search: Optional[str] = None, brand: Optional[str] = None) -> int:
        """
        Đếm tổng số thông tin máy mặc định (không có user_id).
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm
            
        Returns:
            Tổng số bản ghi
        """
        query = select(func.count(DeviceInfo.id)).where(DeviceInfo.user_id == None)
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        if brand:
            query = query.where(DeviceInfo.brand == brand)
        return await db.scalar(query)
    
    @staticmethod
    async def count_for_user(db: AsyncSession, user_id: uuid.UUID, search: Optional[str] = None, brand: Optional[str] = None) -> int:
        """
        Đếm tổng số thông tin máy của một người dùng (bao gồm cả thiết bị mặc định).
        """
        query = select(func.count(DeviceInfo.id)).where(
            or_(DeviceInfo.user_id == user_id, DeviceInfo.user_id == None)
        )
        if search:
            query = query.where(DeviceInfo.model.ilike(f"%{search}%"))
        if brand:
            query = query.where(DeviceInfo.brand == brand)
        return await db.scalar(query)

    @staticmethod
    async def get_distinct_brands(db: AsyncSession) -> List[str]:
        query = select(distinct(DeviceInfo.brand)).order_by(DeviceInfo.brand)
        result = await db.execute(query)
        return result.scalars().all()