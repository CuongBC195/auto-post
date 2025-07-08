from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import uuid

from app.database.database import get_db
from app.dto.subscription_dto import SubscriptionCreate, SubscriptionRead, SubscriptionUpdate, SubscriptionPlanRead, SubscriptionPlanCreate, SubscriptionPlanUpdate
from app.services.user_subscription_service import UserSubscriptionService
from app.services.subscription_plan_service import SubscriptionPlanService
from app.middlewares.auth_middleware import get_current_active_superuser, get_current_user
from app.middlewares.subscription_middleware import check_active_subscription
from app.models.user import User

router = APIRouter()


@router.get("/plans", response_model=List[SubscriptionPlanRead])
async def get_all_subscription_plans(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db)
):
    """
    [PUBLIC] Lấy danh sách tất cả các gói cước (plans).
    
    **Chức năng:**
    - API này cho phép tất cả mọi người truy cập, không yêu cầu đăng nhập.
    - Trả về danh sách tất cả các gói cước có sẵn trong hệ thống.
    - Giúp người dùng xem và so sánh các gói cước trước khi đăng ký.
    """
    return await SubscriptionPlanService.get_all_subscription_plans(db, skip, limit)


@router.post("/plans", response_model=SubscriptionPlanRead, status_code=status.HTTP_201_CREATED)
async def create_subscription_plan(
    data: SubscriptionPlanCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Tạo một gói cước mới.
    
    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Cho phép admin tạo một gói cước mới với các thông tin như tên, giá, thời hạn, v.v.
    - Gói cước này sau đó có thể được gán cho người dùng thông qua API tạo subscription.
    """
    return await SubscriptionPlanService.create_subscription_plan(db, data)


@router.get("/plans/{plan_id}", response_model=SubscriptionPlanRead)
async def get_subscription_plan(
    plan_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    [PUBLIC] Lấy thông tin chi tiết của một gói cước.
    
    **Chức năng:**
    - API này cho phép tất cả mọi người truy cập, không yêu cầu đăng nhập.
    - Trả về thông tin chi tiết của một gói cước cụ thể.
    - Giúp người dùng xem chi tiết về một gói cước trước khi đăng ký.
    """
    return await SubscriptionPlanService.get_subscription_plan(db, plan_id)


@router.put("/plans/{plan_id}", response_model=SubscriptionPlanRead)
async def update_subscription_plan(
    plan_id: uuid.UUID,
    data: SubscriptionPlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Cập nhật thông tin của một gói cước.
    
    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Cho phép admin cập nhật thông tin của một gói cước đã tồn tại.
    """
    return await SubscriptionPlanService.update_subscription_plan(db, plan_id, data)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subscription_plan(
    plan_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Xóa một gói cước.
    
    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Xóa một gói cước khỏi hệ thống.
    - Lưu ý: Chỉ nên xóa các gói cước chưa có người dùng đăng ký.
    """
    await SubscriptionPlanService.delete_subscription_plan(db, plan_id)
    return None


@router.post("/", response_model=SubscriptionRead, status_code=status.HTTP_201_CREATED)
async def create_subscription(
    data: SubscriptionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Tạo và gán thủ công một gói đăng ký cho người dùng.

    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Cho phép admin tạo một bản ghi `UserSubscription` mới và liên kết nó với một `user_id` và `subscription_id` (gói cước) cụ thể.
    - Đây là một hành động quản trị, không nằm trong luồng đăng ký thông thường của người dùng.
    - Hữu ích khi cần gán gói, nâng cấp, hoặc sửa lỗi đăng ký cho người dùng theo cách thủ công.

    **Tham số:**
    - `data`: Chứa `user_id` và `subscription_id` cần gán.
    """
    return await UserSubscriptionService.create_subscription(db, data)


@router.get("/", response_model=List[SubscriptionRead])
async def get_subscriptions(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser) # Thay đổi: Chỉ admin mới có quyền xem tất cả
):
    """
    [ADMIN] Lấy danh sách tất cả các gói đăng ký của người dùng trong hệ thống.

    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Trả về một danh sách các bản ghi `UserSubscription` có phân trang.
    - Bao gồm thông tin chi tiết về người dùng và gói đăng ký.
    - Giúp admin có cái nhìn tổng quan về tình hình đăng ký của tất cả người dùng.
    """
    return await UserSubscriptionService.get_all_subscriptions(db, skip, limit)


@router.get("/me", response_model=SubscriptionRead)
async def get_my_subscription(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    [USER] Lấy thông tin gói đăng ký của chính người dùng đang đăng nhập.

    **Chức năng:**
    - Bất kỳ người dùng nào đã đăng nhập cũng có thể gọi API này.
    - Trả về chi tiết gói đăng ký (`UserSubscription`) mà họ đang sử dụng.
    """
    return await UserSubscriptionService.get_user_subscription(db, current_user.id)


@router.get("/{subscription_id}", response_model=SubscriptionPlanRead)
async def get_subscription_plan_details(
    subscription_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(check_active_subscription())
):
    """
    [USER] Lấy thông tin chi tiết của một GÓI CƯỚC (plan) cụ thể.

    **Chức năng:**
    - Cho phép người dùng xem chi tiết về một gói cước (ví dụ: "Gói Cơ bản", "Gói Chuyên nghiệp").
    - Trả về các thông tin như giá, thời hạn, các quyền lợi (số video, dung lượng, v.v.).
    - `subscription_id` ở đây là ID của gói cước trong bảng `subscriptions`.
    """
    return await SubscriptionPlanService.get_subscription_plan(db, subscription_id)


@router.put("/{user_subscription_id}", response_model=SubscriptionRead)
async def update_subscription(
    user_subscription_id: uuid.UUID,
    data: SubscriptionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Cập nhật thông tin gói đăng ký của một người dùng.

    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Cho phép admin thay đổi thông tin của một bản ghi `UserSubscription` đã tồn tại.
    - Ví dụ: thay đổi ngày hết hạn, hủy kích hoạt gói.
    - `user_subscription_id` ở đây là ID của bản ghi trong bảng `user_subscriptions`.
    """
    return await UserSubscriptionService.update_subscription(db, user_subscription_id, data)



@router.post("/approve/{user_subscription_id}", response_model=SubscriptionRead)
async def approve_user_subscription(
    user_subscription_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Phê duyệt và kích hoạt gói đăng ký cho người dùng.

    **Chức năng:**
    - Đây là API chính trong luồng "người dùng đăng ký -> admin phê duyệt".
    - Sau khi người dùng đăng ký, một bản ghi `UserSubscription` được tạo với `is_active=False`.
    - Admin sẽ gọi API này với `user_subscription_id` tương ứng để chuyển `is_active` thành `True`, chính thức kích hoạt gói cho người dùng.
    """
    return await UserSubscriptionService.approve_subscription(db, user_subscription_id)

@router.delete("/{user_subscription_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subscription(
    user_subscription_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_superuser)
):
    """
    [ADMIN] Xóa bản ghi đăng ký của một người dùng.

    **Chức năng:**
    - API này dành riêng cho quản trị viên (superuser).
    - Xóa một bản ghi `UserSubscription` khỏi cơ sở dữ liệu.
    - Đây là một hành động quản trị, ví dụ như khi người dùng yêu cầu xóa tài khoản hoặc admin cần dọn dẹp dữ liệu.
    - `user_subscription_id` ở đây là ID của bản ghi trong bảng `user_subscriptions`.
    """
    await UserSubscriptionService.delete_subscription(db, user_subscription_id)
    # Không trả về body với status code 204 NO_CONTENT
    return None
