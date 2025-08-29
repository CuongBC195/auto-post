from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, asc, desc, func, Integer
from sqlalchemy.orm import selectinload
from typing import Optional, List
import uuid
import re

from app.models.brand import Brand
from app.dto.brand_dto import BrandCreate, BrandUpdate
from app.models.service import Service


class BrandRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    @staticmethod
    def _format_warranty(warranty: str) -> str:
        """
        Định dạng trường bảo hành.
        
        Args:
            warranty: Trường bảo hành
        
        Returns:
            Trường bảo hành đã định dạng
        """
        if warranty:
            # Kiểm tra nếu chỉ chứa số thì thêm "tháng" ở cuối
            if re.match(r'^\d+$', warranty.strip()):
                warranty = f"{warranty.strip()} tháng"
        return warranty

    @staticmethod
    async def get_last_service_code(db: AsyncSession) -> Optional[str]:
        query = select(Brand.service_code).order_by(Brand.created_at.desc()).limit(1)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_service_code(db: AsyncSession, service_code: str) -> Optional[Brand]:
        query = select(Brand).where(Brand.service_code == service_code)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def create(db: AsyncSession, brand: Brand) -> Brand:
        # Check for duplicates before creating
        existing_brand = await BrandRepository.find_duplicate(
            db=db,
            name=brand.name,
            service_id=brand.service_id,
            device_brand_id=brand.device_brand_id,
            device_type=brand.device_type,
            color=brand.color,
            price=brand.price,
            wholesale_price=brand.wholesale_price,
            warranty=brand.warranty
        )
        if existing_brand:
            raise ValueError(f"Thương hiệu '{brand.name}' với các thuộc tính tương tự đã tồn tại với mã dịch vụ {existing_brand.service_code}")

        if not brand.service_code:
            # Get the service code from the most recently created brand across all services
            query = select(Brand.service_code)\
                .order_by(Brand.created_at.desc())\
                .limit(1)
            
            last_code_result = await db.execute(query)
            last_code = last_code_result.scalar_one_or_none()
            
            if last_code and last_code.startswith("dv") and last_code[2:].isdigit():
                last_number = int(last_code[2:])
                new_number = last_number + 1
                brand.service_code = f"dv{new_number:05d}"
            else:
                brand.service_code = "dv00001"

        # Xử lý trường bảo hành
        if brand.warranty:
            brand.warranty = BrandRepository._format_warranty(brand.warranty)

        db.add(brand)
        await db.commit()
        await db.refresh(brand)
        return brand

    @staticmethod
    async def get_by_id(db: AsyncSession, brand_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).where(Brand.id == brand_id)
        result = await db.execute(query)
        return result.scalars().first()
    
    @staticmethod
    async def get_by_id_with_details(db: AsyncSession, brand_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).options(
            selectinload(Brand.service),
            selectinload(Brand.device_brand)
        ).where(Brand.id == brand_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def get_by_name(db: AsyncSession, name: str, service_id: uuid.UUID) -> Optional[Brand]:
        query = select(Brand).where(Brand.name == name, Brand.service_id == service_id)
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def find_duplicate(
        db: AsyncSession,
        name: str,
        service_id: uuid.UUID,
        device_brand_id: Optional[uuid.UUID],
        device_type: Optional[str],
        color: Optional[str],
        price: Optional[str],
        wholesale_price: Optional[str],
        warranty: Optional[str]
    ) -> Optional[Brand]:
        query = select(Brand).where(
            Brand.name == name,
            Brand.service_id == service_id,
            Brand.device_brand_id == device_brand_id,
            Brand.device_type == device_type,
            Brand.color == color,
            Brand.price == price,
            Brand.wholesale_price == wholesale_price,
            Brand.warranty == warranty
        )
        result = await db.execute(query)
        return result.scalars().first()

    @staticmethod
    async def update(db: AsyncSession, brand_id: uuid.UUID, data: BrandUpdate) -> Optional[Brand]:
        db_brand = await BrandRepository.get_by_id(db, brand_id)
        if not db_brand:
            return None
        update_data = data.dict(exclude_unset=True)
        for key, value in update_data.items():
            # Xử lý trường bảo hành nếu có cập nhật
            if key == 'warranty':
                value = BrandRepository._format_warranty(value)
            setattr(db_brand, key, value)
        await db.commit()
        await db.refresh(db_brand)
        return db_brand

    @staticmethod
    async def delete(db: AsyncSession, brand_id: uuid.UUID) -> bool:
        db_brand = await BrandRepository.get_by_id(db, brand_id)
        if not db_brand:
            return False
        await db.delete(db_brand)
        await db.commit()
        return True

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None, sort_by: Optional[str] = None, sort_order: Optional[str] = 'asc') -> List[Brand]:
        query = select(Brand).options(
            selectinload(Brand.service),
            selectinload(Brand.device_brand)
        )
        
        if service_id:
            query = query.where(Brand.service_id == service_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Brand.name.ilike(search_term))
        
        if sort_by:
            column = getattr(Brand, sort_by, None)
            if column:
                if sort_order == 'desc':
                    query = query.order_by(desc(column))
                else:
                    query = query.order_by(asc(column))
            else:
                # Default sort if column not found
                query = query.order_by(Brand.created_at.desc())
        else:
            query = query.order_by(Brand.created_at.desc())
            
        query = query.offset(skip).limit(limit)
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def count_all(db: AsyncSession, search: Optional[str] = None, service_id: Optional[uuid.UUID] = None) -> int:
        from sqlalchemy import func
        query = select(func.count()).select_from(Brand)
        if service_id:
            query = query.where(Brand.service_id == service_id)
        if search:
            search_term = f"%{search}%"
            query = query.where(Brand.name.ilike(search_term))
        result = await db.execute(query)
        return result.scalar_one()

    @staticmethod
    async def get_unique_brand_names_with_warranty(db: AsyncSession, service_id: uuid.UUID) -> List[dict]:
        """
        Lấy danh sách các tên thương hiệu duy nhất cùng với thông tin bảo hành
        từ bản ghi gần nhất cho mỗi tên thương hiệu của một dịch vụ cụ thể.
        """
        # Subquery để xếp hạng các brand theo tên và ngày tạo
        subquery = (
            select(
                Brand.name,
                Brand.warranty,
                func.row_number().over(
                    partition_by=Brand.name,
                    order_by=Brand.created_at.desc()
                ).label('row_num')
            )
            .where(Brand.service_id == service_id)
            .subquery()
        )

        # Truy vấn từ subquery để lấy những bản ghi có xếp hạng là 1
        query = select(subquery.c.name, subquery.c.warranty).where(subquery.c.row_num == 1)
        result = await db.execute(query)
        
        # Chuyển kết quả thành danh sách các dictionary
        return [{"name": row.name, "warranty": row.warranty} for row in result.all()]