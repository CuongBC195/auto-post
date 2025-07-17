from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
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
        db_device_info = DeviceInfo(
            model=data.model,
            release_date=data.release_date,
            screen=data.screen,
            chip_ram=data.chip_ram,
            camera=data.camera,
            battery=data.battery,
            connectivity_os=data.connectivity_os,
            color_english=data.color_english,
            dimensions_weight=data.dimensions_weight,
            warranty=data.warranty
        )
        
        # Lưu vào database
        db.add(db_device_info)
        await db.commit()
        await db.refresh(db_device_info)
        
        return db_device_info
    
    @staticmethod
    async def get_by_id(db: AsyncSession, device_info_id: uuid.UUID) -> Optional[DeviceInfo]:
        """
        Lấy thông tin máy bằng ID.
        
        Args:
            db: Database session
            device_info_id: ID của thông tin máy
            
        Returns:
            Đối tượng DeviceInfo hoặc None nếu không tìm thấy
        """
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
        result = await db.execute(select(DeviceInfo).where(DeviceInfo.model == model))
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
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: str = None, brand: str = None) -> List[DeviceInfo]:
        """
        Lấy danh sách tất cả thông tin máy với phân trang và tìm kiếm.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        from sqlalchemy import or_
        
        query = select(DeviceInfo)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        # Sắp xếp và phân trang
        query = query.order_by(DeviceInfo.release_date.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: str = None, brand: str = None) -> List[DeviceInfo]:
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
        from sqlalchemy import or_
        
        query = select(DeviceInfo).where(DeviceInfo.user_id == user_id)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        # Sắp xếp và phân trang
        query = query.order_by(DeviceInfo.release_date.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_default_devices(db: AsyncSession, skip: int = 0, limit: int = 100, search: str = None, brand: str = None) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy mặc định (không có user_id).
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Danh sách các đối tượng DeviceInfo
        """
        from sqlalchemy import or_
        
        query = select(DeviceInfo).where(DeviceInfo.user_id == None)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        # Sắp xếp và phân trang
        query = query.order_by(DeviceInfo.release_date.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def get_all_for_user(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100, search: str = None, brand: str = None) -> List[DeviceInfo]:
        """
        Lấy danh sách thông tin máy mặc định và của người dùng cụ thể.
        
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
        from sqlalchemy import or_
        
        query = select(DeviceInfo).where(or_(DeviceInfo.user_id == None, DeviceInfo.user_id == user_id))
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        # Sắp xếp và phân trang
        query = query.order_by(DeviceInfo.release_date.desc()).offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
        
    @staticmethod
    async def count_all(db: AsyncSession, search: str = None, brand: str = None) -> int:
        """
        Đếm tổng số thông tin máy.
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Tổng số bản ghi
        """
        from sqlalchemy import func, or_
        
        query = select(func.count()).select_from(DeviceInfo)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        result = await db.execute(query)
        return result.scalar_one()
    
    @staticmethod
    async def count_by_user_id(db: AsyncSession, user_id: uuid.UUID, search: str = None, brand: str = None) -> int:
        """
        Đếm tổng số thông tin máy của một người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Tổng số bản ghi
        """
        from sqlalchemy import func, or_
        
        query = select(func.count()).select_from(DeviceInfo).where(DeviceInfo.user_id == user_id)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        result = await db.execute(query)
        return result.scalar_one()
    
    @staticmethod
    async def count_default_devices(db: AsyncSession, search: str = None, brand: str = None) -> int:
        """
        Đếm tổng số thông tin máy mặc định (không có user_id).
        
        Args:
            db: Database session
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Tổng số bản ghi
        """
        from sqlalchemy import func, or_
        
        query = select(func.count()).select_from(DeviceInfo).where(DeviceInfo.user_id == None)
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        result = await db.execute(query)
        return result.scalar_one()
    
    @staticmethod
    async def count_all_for_user(db: AsyncSession, user_id: uuid.UUID, search: str = None, brand: str = None) -> int:
        """
        Đếm tổng số thông tin máy mặc định và của người dùng cụ thể.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            search: Từ khóa tìm kiếm
            brand: Thương hiệu
            
        Returns:
            Tổng số bản ghi
        """
        from sqlalchemy import func, or_
        
        query = select(func.count()).select_from(DeviceInfo).where(or_(DeviceInfo.user_id == None, DeviceInfo.user_id == user_id))
        
        # Áp dụng điều kiện tìm kiếm nếu có
        if search:
            search_term = f"%{search}%"
            query = query.where(
                or_(
                    DeviceInfo.model.ilike(search_term),
                    DeviceInfo.screen.ilike(search_term),
                    DeviceInfo.chip_ram.ilike(search_term),
                    DeviceInfo.camera.ilike(search_term),
                    DeviceInfo.battery.ilike(search_term),
                    DeviceInfo.connectivity_os.ilike(search_term),
                    DeviceInfo.color_english.ilike(search_term),
                    DeviceInfo.dimensions_weight.ilike(search_term)
                )
            )
        
        # Áp dụng điều kiện thương hiệu nếu có
        if brand:
            query = query.where(DeviceInfo.model.ilike(f"%{brand}%"))
        
        result = await db.execute(query)
        return result.scalar_one()