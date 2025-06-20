from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Optional

from app.database.database import get_db
from app.dto.user_dto import UserCreate, UserRead, UserUpdate
from app.services.user_service import UserService
from app.middlewares.auth_middleware import get_current_user


router = APIRouter()


class SystemPromptUpdate(BaseModel):
    custom_system_prompt: Optional[str] = None


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register_user(
    data: UserCreate,
    db: AsyncSession = Depends(get_db)
):
    """
    Đăng ký người dùng mới.
    
    - **email**: Email của người dùng, phải là định dạng email hợp lệ
    - **password**: Mật khẩu của người dùng, tối thiểu 8 ký tự
    - **full_name**: Họ tên đầy đủ của người dùng (tùy chọn)
    """
    try:
        user = await UserService.register_user(db=db, data=data)
        return user
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi đăng ký người dùng: {str(e)}"
        )


@router.get("/me", response_model=UserRead)
async def get_current_user_info(
    current_user = Depends(get_current_user)
):
    """
    Lấy thông tin của người dùng hiện tại (đã đăng nhập).
    """
    return current_user


@router.put("/me", response_model=UserRead)
async def update_current_user(
    data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Cập nhật thông tin của người dùng hiện tại (đã đăng nhập).
    
    - **full_name**: Họ tên đầy đủ mới của người dùng
    - **custom_system_prompt**: System prompt tuỳ chỉnh cho AI (tùy chọn)
    """
    try:
        updated_user = await UserService.update_user(
            db=db, 
            user_id=current_user.id, 
            data=data
        )
        return updated_user
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi cập nhật thông tin người dùng: {str(e)}"
        )


@router.get("/me/system-prompt", response_model=SystemPromptUpdate)
async def get_system_prompt(current_user = Depends(get_current_user)):
    """
    Lấy system prompt tuỳ chỉnh của người dùng hiện tại.
    """
    return {"custom_system_prompt": current_user.custom_system_prompt}


@router.put("/me/system-prompt", response_model=SystemPromptUpdate)
async def update_system_prompt(
    data: SystemPromptUpdate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Cập nhật system prompt tuỳ chỉnh cho người dùng hiện tại.
    - **custom_system_prompt**: System prompt tuỳ chỉnh cho AI (tùy chọn)
    """
    from app.repositories.user_repository import UserRepository
    user = await UserRepository.get_by_id(db, current_user.id)
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    user.custom_system_prompt = data.custom_system_prompt
    await db.commit()
    await db.refresh(user)
    return {"custom_system_prompt": user.custom_system_prompt}
