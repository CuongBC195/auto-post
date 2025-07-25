from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import uuid
from sqlalchemy.orm import joinedload

from app.models.user_device import UserDevice
from app.dto.user_device_dto import UserDeviceCreate, UserDeviceUpdate
from app.models.device_storage import DeviceStorage
from app.models.color import Color


class UserDeviceRepository:
    """
    Repository xử lý các thao tác CRUD cho đối tượng UserDevice.
    """
    
    @staticmethod
    async def create(db: AsyncSession, data: UserDeviceCreate) -> UserDevice:
        """
        Tạo một thông tin thiết bị của người dùng mới.
        
        Args:
            db: Database session
            data: Dữ liệu tạo thông tin thiết bị
            
        Returns:
            Đối tượng UserDevice đã tạo
        """
        # Tạo mã sản phẩm tự động nếu không được cung cấp
        product_code = data.product_code
        if not product_code:
            # Lấy mã sản phẩm lớn nhất hiện tại
            result = await db.execute(
                select(UserDevice.product_code)
                .where(UserDevice.product_code.like("SP%"))
                .order_by(UserDevice.product_code.desc())
                .limit(1)
            )
            last_code = result.scalar_one_or_none()
            
            if last_code:
                # Trích xuất số từ mã sản phẩm cuối cùng và tăng lên 1
                last_number = int(last_code[2:])
                new_number = last_number + 1
                product_code = f"SP{new_number:06d}"  # Format với 6 chữ số, ví dụ: SP000001
            else:
                # Nếu chưa có mã sản phẩm nào, bắt đầu từ SP000001
                product_code = "SP000001"
        
        # Tạo đối tượng UserDevice
        db_user_device = UserDevice(
            user_id=data.user_id,
            device_info_id=data.device_info_id,
            color_id=data.color_id,
            device_storage_id=data.device_storage_id,
            product_code=product_code,
            warranty=data.warranty,
            device_condition=data.device_condition,
            device_type=data.device_type,
            battery_condition=data.battery_condition,
            price=data.price,
            inventory=data.inventory,
            notes=data.notes
        )
        
        # Lưu vào database
        db.add(db_user_device)
        await db.commit()
        await db.refresh(db_user_device)
        
        return db_user_device
    
    @staticmethod
    async def get_by_id(db: AsyncSession, user_device_id: uuid.UUID) -> Optional[UserDevice]:
        """
        Lấy thông tin thiết bị của người dùng bằng ID.
        
        Args:
            db: Database session
            user_device_id: ID của thông tin thiết bị
            
        Returns:
            Đối tượng UserDevice hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserDevice)
            .where(UserDevice.id == user_device_id)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_id_with_details(db: AsyncSession, user_device_id: uuid.UUID) -> Optional[UserDevice]:
        """
        Lấy thông tin chi tiết thiết bị của người dùng bằng ID, bao gồm thông tin liên quan.
        
        Args:
            db: Database session
            user_device_id: ID của thông tin thiết bị
            
        Returns:
            Đối tượng UserDevice với thông tin liên quan hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserDevice)
            .options(
                joinedload(UserDevice.device_info),
                joinedload(UserDevice.color),
                joinedload(UserDevice.device_storage)
            )
            .where(UserDevice.id == user_device_id)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_user_id(db: AsyncSession, user_id: uuid.UUID, skip: int = 0, limit: int = 100) -> List[UserDevice]:
        """
        Lấy danh sách thiết bị của người dùng bằng user_id.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            
        Returns:
            Danh sách các đối tượng UserDevice
        """
        result = await db.execute(
            select(UserDevice)
            .where(UserDevice.user_id == user_id)
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_by_user_id_with_details(
        db: AsyncSession, 
        user_id: uuid.UUID, 
        skip: int = 0, 
        limit: int = 100,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = 'asc'
    ) -> List[UserDevice]:
        query = (
            select(UserDevice)
            .options(
                joinedload(UserDevice.device_info),
                joinedload(UserDevice.color),
                joinedload(UserDevice.device_storage)
            )
            .where(UserDevice.user_id == user_id)
        )

        # Sắp xếp
        if sort_by:
            if hasattr(UserDevice, sort_by):
                column = getattr(UserDevice, sort_by)
                if sort_order == 'desc':
                    query = query.order_by(column.desc())
                else:
                    query = query.order_by(column.asc())
            elif sort_by in ['storageCapacity', 'capacity']:
                # JOIN cứng vào DeviceStorage để order_by hoạt động
                query = query.join(DeviceStorage, UserDevice.device_storage_id == DeviceStorage.id)
                if sort_order == 'desc':
                    query = query.order_by(DeviceStorage.capacity.desc())
                else:
                    query = query.order_by(DeviceStorage.capacity.asc())
            elif sort_by in ['colorName', 'color', 'name']:
                # JOIN cứng vào Color để order_by hoạt động
                query = query.join(Color, UserDevice.color_id == Color.id)
                if sort_order == 'desc':
                    query = query.order_by(Color.name.desc())
                else:
                    query = query.order_by(Color.name.asc())

        query = query.offset(skip).limit(limit)
        
        result = await db.execute(query)
        return result.scalars().all()
    
    @staticmethod
    async def update(db: AsyncSession, user_device_id: uuid.UUID, data: UserDeviceUpdate) -> Optional[UserDevice]:
        """
        Cập nhật thông tin thiết bị của người dùng.
        
        Args:
            db: Database session
            user_device_id: ID của thông tin thiết bị
            data: Dữ liệu cập nhật
            
        Returns:
            Đối tượng UserDevice đã cập nhật hoặc None nếu không tìm thấy
        """
        db_user_device = await UserDeviceRepository.get_by_id(db, user_device_id)
        
        if not db_user_device:
            return None
        
        # Cập nhật các trường
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            setattr(db_user_device, key, value)
        
        # Lưu thay đổi
        await db.commit()
        await db.refresh(db_user_device)
        
        return db_user_device
    
    @staticmethod
    async def delete(db: AsyncSession, user_device_id: uuid.UUID) -> bool:
        """
        Xóa thông tin thiết bị của người dùng.
        
        Args:
            db: Database session
            user_device_id: ID của thông tin thiết bị
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        db_user_device = await UserDeviceRepository.get_by_id(db, user_device_id)
        
        if not db_user_device:
            return False
        
        await db.delete(db_user_device)
        await db.commit()
        
        return True
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[UserDevice]:
        """
        Lấy danh sách thông tin thiết bị của người dùng với phân trang.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            
        Returns:
            Danh sách các đối tượng UserDevice
        """
        result = await db.execute(
            select(UserDevice)
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_all_with_details(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[UserDevice]:
        """
        Lấy danh sách chi tiết thông tin thiết bị của người dùng với phân trang, bao gồm thông tin liên quan.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa trả về
            
        Returns:
            Danh sách các đối tượng UserDevice với thông tin liên quan
        """
        result = await db.execute(
            select(UserDevice)
            .options(
                joinedload(UserDevice.device_info),
                joinedload(UserDevice.color),
                joinedload(UserDevice.device_storage)
            )
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()
    
    @staticmethod
    async def get_by_product_code_and_user_id(db: AsyncSession, product_code: str, user_id: uuid.UUID) -> Optional[UserDevice]:
        """
        Lấy thông tin thiết bị của người dùng bằng product_code và user_id.
        
        Args:
            db: Database session
            product_code: Mã sản phẩm
            user_id: ID của người dùng
            
        Returns:
            Đối tượng UserDevice hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(UserDevice)
            .where(UserDevice.product_code == product_code)
            .where(UserDevice.user_id == user_id)
        )
        return result.scalars().first()