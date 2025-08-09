from fastapi import APIRouter

from app.controllers import (
    brand_controller,
    service_controller,
    auth_controller,
    user_controller,
    facebook_controller,
    instagram_controller,
    youtube_controller,
    scheduled_video_controller,
    subscription_controller,
    admin_controller,
    task_controller,
    device_info_controller,
    color_controller,
    user_device_controller,
    device_color_controller,
    device_storage_controller,
    chatbot_controller,
    device_brand_controller,
    product_component_controller,
    category_controller,
    property_controller,
    warranty_service_controller,
)
from app.controllers.device_storage_controller import router as storage_router


api_router = APIRouter()

# Các router hiện có
api_router.include_router(auth_controller.router, prefix="/auth", tags=["auth"])
api_router.include_router(user_controller.router, prefix="/users", tags=["users"])
api_router.include_router(facebook_controller.router, prefix="/facebook", tags=["facebook"])
api_router.include_router(instagram_controller.router, prefix="/instagram", tags=["instagram"])
api_router.include_router(youtube_controller.router, prefix="/youtube", tags=["youtube"])
api_router.include_router(
    scheduled_video_controller.router,
    prefix="/scheduled-videos",
    tags=["scheduled-videos"],
)
api_router.include_router(admin_controller.router, prefix="/admin", tags=["admin"])
api_router.include_router(task_controller.task_router, prefix="/tasks", tags=["tasks"])


# Thêm các router mới
api_router.include_router(
    subscription_controller.router, prefix="/subscriptions", tags=["subscriptions"]
)
api_router.include_router(device_info_controller.router, tags=["device-info"])
api_router.include_router(color_controller.router, tags=["colors"])
api_router.include_router(user_device_controller.router, tags=["user-devices"])
api_router.include_router(device_color_controller.router, tags=["device-colors"])
api_router.include_router(device_storage_controller.router, tags=["device-storages"])
api_router.include_router(brand_controller.router, tags=["brand"])
api_router.include_router(service_controller.router, tags=["services"])

# Thêm route cho /storages/{storage_id} để tương thích với frontend
api_router.include_router(storage_router, prefix="/storages", tags=["storages"])
api_router.include_router(chatbot_controller.router, prefix="/chatbot", tags=["chatbot"])
api_router.include_router(device_brand_controller.router, tags=["device-brands"])

# Thêm các router mới cho product components, categories, và properties
api_router.include_router(
    product_component_controller.router,
    prefix="/product-components",
    tags=["product-components"],
)
api_router.include_router(
    category_controller.router, prefix="/categories", tags=["categories"]
)
api_router.include_router(
    property_controller.router, prefix="/properties", tags=["properties"]
)
api_router.include_router(
    warranty_service_controller.router,
    prefix="/warranty-services",
    tags=["warranty-services"],
)
