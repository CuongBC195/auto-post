import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select

from app.database.database import engine
from app.models.user_role import UserRole
from app.dto.role_dto import RoleCreate
from app.dto.permission_dto import PermissionCreate
from app.services.role_service import RoleService
from app.services.permission_service import PermissionService


async def init_permissions(db: AsyncSession):
    """Khởi tạo các quyền cơ bản."""
    permissions = [
        PermissionCreate(name="Xem vai trò", code="view_roles", description="Xem danh sách và chi tiết vai trò"),
        PermissionCreate(name="Xem quyền", code="view_permissions", description="Xem danh sách và chi tiết quyền"),
        PermissionCreate(name="Xem gói đăng ký", code="view_subscriptions", description="Xem danh sách và chi tiết gói đăng ký"),
        PermissionCreate(name="Quản lý video", code="manage_videos", description="Tải lên, xem, sửa, xóa video"),
        PermissionCreate(name="Lên lịch đăng bài", code="schedule_posts", description="Lên lịch đăng bài tự động"),
        PermissionCreate(name="Quản lý tài khoản MXH", code="manage_social_accounts", description="Thêm, xem, sửa, xóa tài khoản mạng xã hội"),
        PermissionCreate(name="Sinh nội dung AI", code="generate_ai_content", description="Sử dụng AI để sinh nội dung"),
    ]
    
    for permission_data in permissions:
        try:
            existing = await PermissionService.get_permission_by_code(db, permission_data.code)
            if not existing:
                await PermissionService.create_permission(db, permission_data)
                print(f"Đã tạo quyền: {permission_data.name}")
        except Exception:
            pass

async def init_roles(db: AsyncSession):
    """Khởi tạo các vai trò cơ bản."""
    roles = [
        RoleCreate(name="basic", description="Người dùng cơ bản"),
        RoleCreate(name="premium", description="Người dùng premium"),
        RoleCreate(name="professional", description="Người dùng chuyên nghiệp"),
        RoleCreate(name="admin", description="Quản trị viên"),
    ]
    
    for role_data in roles:
        try:
            existing = await RoleService.get_role_by_name(db, role_data.name)
            if not existing:
                await RoleService.create_role(db, role_data)
                print(f"Đã tạo vai trò: {role_data.name}")
        except Exception:
            pass

async def assign_permissions_to_roles(db: AsyncSession):
    """Gán quyền cho các vai trò."""
    try:
        permissions = await PermissionService.get_all_permissions(db)
        permission_dict = {p.code: p for p in permissions}
        
        result = await db.execute(
            select(UserRole).options(selectinload(UserRole.permissions))
        )
        roles = result.scalars().unique().all()
        role_dict = {r.name: r for r in roles}
        
        if "basic" in role_dict:
            basic_role = role_dict["basic"]
            codes = ["view_roles", "manage_videos", "manage_social_accounts"]
            basic_role.permissions = [p for c, p in permission_dict.items() if c in codes]

        if "premium" in role_dict:
            premium_role = role_dict["premium"]
            codes = ["view_roles", "manage_videos", "manage_social_accounts", "schedule_posts"]
            premium_role.permissions = [p for c, p in permission_dict.items() if c in codes]

        if "professional" in role_dict:
            professional_role = role_dict["professional"]
            codes = ["view_roles", "manage_videos", "manage_social_accounts", "schedule_posts", "generate_ai_content"]
            professional_role.permissions = [p for c, p in permission_dict.items() if c in codes]

        if "admin" in role_dict:
            admin_role = role_dict["admin"]
            admin_role.permissions = list(permission_dict.values())
        
        await db.commit()
        print("Đã gán quyền cho các vai trò.")

    except Exception:
        await db.rollback()

async def main():
    async with engine.begin() as conn:
        async with AsyncSession(conn) as db:
            print("Bắt đầu khởi tạo quyền...")
            await init_permissions(db)
            print("Bắt đầu khởi tạo vai trò...")
            await init_roles(db)
            print("Bắt đầu gán quyền cho vai trò...")
            await assign_permissions_to_roles(db)
            print("Hoàn tất.")

if __name__ == "__main__":
    # Add helper methods to services to avoid creating existing items
    PermissionService.get_permission_by_code = lambda db, code: PermissionRepository.get_by_code(db, code)
    RoleService.get_role_by_name = lambda db, name: RoleRepository.get_by_name(db, name)
    from app.repositories.permission_repository import PermissionRepository
    from app.repositories.role_repository import RoleRepository
    asyncio.run(main())