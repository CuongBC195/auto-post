from fastapi import APIRouter

from app.configs.settings import settings
from app.controllers import (
    auth_controller,
    user_controller,
    social_account_controller
    # media_controller,
    # post_controller,
    # schedule_controller
)

# Tạo API router chính
api_router = APIRouter()

# Đăng ký các router con

api_router.include_router(
    auth_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/auth",
    tags=["Authentication"]
)

api_router.include_router(
    user_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/users",
    tags=["Users"]
)

api_router.include_router(
    social_account_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/social-accounts",
    tags=["Social Accounts"]
)

# api_router.include_router(
#     media_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/media",
#     tags=["Media"]
# )

# api_router.include_router(
#     post_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/posts",
#     tags=["Posts"]
# )

# api_router.include_router(
#     schedule_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/schedules",
#     tags=["Schedules"]
# )
