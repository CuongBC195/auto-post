from fastapi import APIRouter
from app.configs.settings import settings
from app.controllers import (
  auth_controller, 
  facebook_controller, 
  user_controller, 
  youtube_controller,
  instagram_controller,
  scheduled_video_controller,
  media_controller,
  websocket_controller,
  )
# Tạo API router chính
api_router = APIRouter()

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
    facebook_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/facebook",
    tags=["Facebook"]
)

api_router.include_router(
    instagram_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/instagram",
    tags=["Instagram"]
)

api_router.include_router(
    youtube_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/youtube",
    tags=["YouTube"]
)

api_router.include_router(
    scheduled_video_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/scheduled-videos",
    tags=["Scheduled Videos"]
)

api_router.include_router(
    media_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/media",
    tags=["Media"]
)

api_router.include_router(
    websocket_controller.router,
    prefix=f"{settings.API_V1_PREFIX}/websocket",
    tags=["Websocket"]
)
      
# api_router.include_router(
#     post_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/posts",
#     tags=["Posts"]
# )

# api_router.include_router(
#     media_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/media",
#     tags=["Media"]
# )

# api_router.include_router(
#     schedule_controller.router,
#     prefix=f"{settings.API_V1_PREFIX}/schedules",
#     tags=["Schedules"]
# )
