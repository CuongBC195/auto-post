from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional
import uuid

from app.database.database import get_db
from app.dto.brand_dto import BrandCreate, BrandUpdate, BrandRead
from app.services.brand_service import BrandService
from app.dto.response import ResponseModel
from app.middlewares.auth_middleware import get_current_user
from app.models.user import User

router = APIRouter(prefix="/brands", tags=["Brands"])

@router.post("", response_model=ResponseModel[BrandRead])
async def create_brand(
    data: BrandCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        brand = await BrandService.create_brand(db, data)
        return ResponseModel.success(data=brand, message="Tạo thương hiệu thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.get("/{brand_id}", response_model=ResponseModel[BrandRead])
async def get_brand(
    brand_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        brand = await BrandService.get_brand(db, brand_id)
        return ResponseModel.success(data=brand, message="Lấy thông tin thương hiệu thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

@router.get("", response_model=ResponseModel[List[BrandRead]])
async def get_all_brands(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    search: Optional[str] = Query(None),
    service_id: Optional[uuid.UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        total = await BrandService.count_brands(db, search, service_id)
        brands = await BrandService.get_all_brands(db, skip, limit, search, service_id)
        return ResponseModel(
            data=brands,
            message="Lấy danh sách thương hiệu thành công",
            metadata={
                "total": total,
                "page": skip // limit + 1,
                "limit": limit,
                "total_pages": (total + limit - 1) // limit
            }
        )
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.put("/{brand_id}", response_model=ResponseModel[BrandRead])
async def update_brand(
    brand_id: uuid.UUID,
    data: BrandUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        brand = await BrandService.update_brand(db, brand_id, data)
        return ResponseModel.success(data=brand, message="Cập nhật thương hiệu thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@router.delete("/{brand_id}", response_model=ResponseModel[bool])
async def delete_brand(
    brand_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        result = await BrandService.delete_brand(db, brand_id)
        return ResponseModel.success(data=result, message="Xóa thương hiệu thành công")
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) 