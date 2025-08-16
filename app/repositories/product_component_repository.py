from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional, List
import uuid
from sqlalchemy.orm import selectinload
from sqlalchemy import func

from app.models.product_component import ProductComponent
from app.dto.product_component_dto import ProductComponentCreate, ProductComponentUpdate


class ProductComponentRepository:
    """Repository xử lý các thao tác CRUD cho đối tượng ProductComponent."""
    
    @staticmethod
    async def create(db: AsyncSession, data: ProductComponentCreate) -> ProductComponent:
        """Tạo một thành phần sản phẩm mới."""
        # Kiểm tra trùng lặp trước khi tạo
        existing_component = await ProductComponentRepository.find_duplicate(
            db=db,
            user_id=data.user_id,
            product_name=data.product_name,
            trademark=data.trademark,
            category=data.category
        )
        if existing_component:
            raise ValueError(f"Linh kiện '{data.product_name}' với các thuộc tính tương tự đã tồn tại với mã sản phẩm {existing_component.product_code}")

        # Tạo đối tượng ProductComponent
        db_product_component = ProductComponent(
            product_code=data.product_code,
            product_name=data.product_name,
            amount=data.amount,
            trademark=data.trademark,
            guarantee=data.guarantee,
            stock=data.stock,
            description=data.description,
            product_photo=data.product_photo,
            product_link=data.product_link,
            user_id=data.user_id,
            category=data.category
        )
        
        # Handle properties as JSON string if provided
        if data.properties is not None:
            # Validate that properties is a valid JSON string
            try:
                import json
                if data.properties:  # Only validate if not empty
                    json.loads(data.properties)
                db_product_component.properties = data.properties
            except json.JSONDecodeError:
                raise ValueError("Properties must be a valid JSON string")
        
        # Lưu vào database
        db.add(db_product_component)
        await db.commit()
        await db.refresh(db_product_component)
        
        return db_product_component
    
    @staticmethod
    async def get_by_id(db: AsyncSession, product_component_id: uuid.UUID) -> Optional[ProductComponent]:
        """
        Lấy thông tin thành phần sản phẩm bằng ID.
        
        Args:
            db: Database session
            product_component_id: ID của thành phần sản phẩm
            
        Returns:
            Đối tượng ProductComponent hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(ProductComponent)
            .where(ProductComponent.id == product_component_id)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_product_code(db: AsyncSession, product_code: str) -> Optional[ProductComponent]:
        """
        Lấy thông tin thành phần sản phẩm bằng mã sản phẩm.
        
        Args:
            db: Database session
            product_code: Mã sản phẩm
            
        Returns:
            Đối tượng ProductComponent hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(ProductComponent)
            .where(ProductComponent.product_code == product_code)
        )
        return result.scalars().first()
    
    @staticmethod
    async def get_by_product_code_and_user_id(db: AsyncSession, product_code: str, user_id: uuid.UUID) -> Optional[ProductComponent]:
        """
        Lấy thông tin thành phần sản phẩm bằng mã sản phẩm và user_id.
        
        Args:
            db: Database session
            product_code: Mã sản phẩm
            user_id: ID của người dùng
            
        Returns:
            Đối tượng ProductComponent hoặc None nếu không tìm thấy
        """
        result = await db.execute(
            select(ProductComponent)
            .where(ProductComponent.product_code == product_code)
            .where(ProductComponent.user_id == user_id)
        )
        return result.scalars().first()

    @staticmethod
    async def find_duplicate(
        db: AsyncSession, 
        user_id: uuid.UUID, 
        product_name: str, 
        trademark: Optional[str],
        category: Optional[str]
    ) -> Optional[ProductComponent]:
        # Tìm linh kiện có cùng user_id, product_name, trademark, và category
        query = select(ProductComponent).where(
            ProductComponent.user_id == user_id,
            ProductComponent.product_name == product_name,
            ProductComponent.trademark == trademark,
            ProductComponent.category == category
        )
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def update(db: AsyncSession, product_component_id: uuid.UUID, data: ProductComponentUpdate) -> Optional[ProductComponent]:
        """Cập nhật thông tin thành phần sản phẩm."""
        db_product_component = await ProductComponentRepository.get_by_id(db, product_component_id)
        
        if not db_product_component:
            return None
        
        # Cập nhật các trường
        update_data = data.dict(exclude_unset=True)
        
        # Handle properties as JSON string if provided
        properties = update_data.pop('properties', None)
        
        # Update other fields
        for field, value in update_data.items():
            setattr(db_product_component, field, value)
        
        # Handle properties as JSON string if provided
        if properties is not None:
            # Validate that properties is a valid JSON string
            try:
                import json
                if properties:  # Only validate if not empty
                    json.loads(properties)
                db_product_component.properties = properties
            except json.JSONDecodeError:
                raise ValueError("Properties must be a valid JSON string")
        
        # Lưu thay đổi
        await db.commit()
        await db.refresh(db_product_component)
        
        return db_product_component
    
    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, sort_by: Optional[str] = None, sort_order: Optional[str] = None, user_id: Optional[uuid.UUID] = None) -> tuple[List[ProductComponent], int]:
        """
        Lấy danh sách thành phần sản phẩm với phân trang và sắp xếp.
        
        Args:
            db: Database session
            skip: Số lượng bản ghi bỏ qua
            limit: Số lượng bản ghi tối đa
            sort_by: Trường để sắp xếp
            sort_order: Hướng sắp xếp (asc hoặc desc)
            user_id: ID của người dùng (nếu được cung cấp, chỉ lấy sản phẩm của người dùng này)
            
        Returns:
            Tuple (danh sách ProductComponent, tổng số bản ghi)
        """
        # Query để đếm tổng số bản ghi
        count_query = select(func.count(ProductComponent.id))
        if user_id:
            count_query = count_query.where(ProductComponent.user_id == user_id)
        
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        # Query để lấy dữ liệu
        query = select(ProductComponent)
        
        # Lọc theo user_id nếu được cung cấp
        if user_id:
            query = query.where(ProductComponent.user_id == user_id)
        
        # Thêm sắp xếp nếu được chỉ định
        if sort_by and hasattr(ProductComponent, sort_by):
            sort_column = getattr(ProductComponent, sort_by)
            if sort_order and sort_order.lower() == 'desc':
                query = query.order_by(sort_column.desc())
            else:
                query = query.order_by(sort_column.asc())
        
        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        data = result.scalars().all()
        
        return data, total
    
    @staticmethod
    async def delete(db: AsyncSession, product_component_id: uuid.UUID) -> bool:
        """
        Xóa thành phần sản phẩm.
        
        Args:
            db: Database session
            product_component_id: ID của thành phần sản phẩm
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        db_product_component = await ProductComponentRepository.get_by_id(db, product_component_id)
        
        if not db_product_component:
            return False
        
        await db.delete(db_product_component)
        await db.commit()
        
        return True

    @staticmethod
    async def get_distinct_categories(db: AsyncSession, user_id: uuid.UUID) -> List[str]:
        """Lấy danh sách danh mục không trùng lặp của người dùng."""
        query = select(ProductComponent.category).where(
            ProductComponent.user_id == user_id,
            ProductComponent.category.isnot(None),
            ProductComponent.category != ''
        ).distinct()
        
        result = await db.execute(query)
        categories = result.scalars().all()
        return [cat for cat in categories if cat]

    @staticmethod
    async def get_distinct_trademarks(db: AsyncSession, user_id: uuid.UUID) -> List[str]:
        """Lấy danh sách thương hiệu không trùng lặp của người dùng."""
        query = select(ProductComponent.trademark).where(
            ProductComponent.user_id == user_id,
            ProductComponent.trademark.isnot(None),
            ProductComponent.trademark != ''
        ).distinct()
        
        result = await db.execute(query)
        trademarks = result.scalars().all()
        return [trademark for trademark in trademarks if trademark]

    @staticmethod
    async def get_distinct_properties(db: AsyncSession, user_id: uuid.UUID) -> List[str]:
        """Lấy danh sách thuộc tính không trùng lặp của người dùng."""
        query = select(ProductComponent.properties).where(
            ProductComponent.user_id == user_id,
            ProductComponent.properties.isnot(None),
            ProductComponent.properties != ''
        ).distinct()
        
        result = await db.execute(query)
        properties = result.scalars().all()
        return [prop for prop in properties if prop]
    