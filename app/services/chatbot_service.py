import httpx
from typing import Dict, Any
import logging
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.models.user_device import UserDevice
from app.models.user import User
from app.models.brand import Brand
from app.repositories.device_color_repository import DeviceColorRepository
from app.repositories.device_storage_repository import DeviceStorageRepository
from app.repositories.user_device_repository import UserDeviceRepository
from app.repositories.brand_repository import BrandRepository
from app.database.database import async_session
from app.configs.settings import settings


logger = logging.getLogger(__name__)

CHATBOT_API_BASE_URL = settings.CHATBOT_API_BASE_URL

def parse_battery_condition(condition: str) -> float:
    """
    Chuyển đổi tình trạng pin từ string (ví dụ "99%") sang float.
    """
    if condition:
        try:
            return float(condition.replace('%', '').strip())
        except (ValueError, AttributeError):
            return 0.0
    return 0.0

async def get_product_data(db: AsyncSession, user_device: UserDevice) -> Dict[str, Any]:
    """
    Chuyển đổi đối tượng UserDevice thành dictionary cho Chatbot API.
    Lấy thêm dữ liệu từ database nếu cần.
    """
    device_info = user_device.device_info
    
    available_colors = await DeviceColorRepository.get_colors_by_device_info_id(db, device_info.id)
    available_storages = await DeviceStorageRepository.get_by_device_info_id(db, device_info.id)

    return {
        "ma_san_pham": user_device.product_code,
        "model": device_info.model if device_info else None,
        "mau_sac": user_device.color.name if user_device.color else None,
        "dung_luong": str(user_device.device_storage.capacity) + "GB" if user_device.device_storage else None,
        "bao_hanh": user_device.warranty,
        "tinh_trang_may": user_device.device_condition,
        "loai_thiet_bi": user_device.device_type,
        "tinh_trang_pin": parse_battery_condition(user_device.battery_condition),
        "gia": user_device.price,
        "ton_kho": user_device.inventory,
        "ghi_chu": user_device.notes,
        "ra_mat": device_info.release_date if device_info else None,
        "man_hinh": device_info.screen if device_info else None,
        "chip_ram": device_info.chip_ram if device_info else None,
        "camera": device_info.camera if device_info else None,
        "pin_mah": device_info.battery if device_info else None,
        "ket_noi_hdh": device_info.connectivity_os if device_info else None,
        "mau_sac_tieng_anh": device_info.color_english if device_info else None,
        "kich_thuoc_trong_luong": device_info.dimensions_weight if device_info else None,
        "mau_sac_available": ", ".join([c.name for c in available_colors]) if available_colors else None,
        "dung_luong_available": ", ".join([str(s.capacity) + "GB" for s in available_storages]) if available_storages else None,
    }

async def get_service_data(brand: Brand) -> Dict[str, Any]:
    """
    Chuyển đổi đối tượng Brand thành dictionary cho ServiceRow schema.
    """
    service = brand.service
    return {
        "ma_dich_vu": brand.service_code,
        "ten_dich_vu": service.name,
        "hang_san_pham": brand.device_brand.name if brand.device_brand else None,
        "ten_san_pham": brand.device_type,
        "hang_dich_vu": brand.name,
        "gia": float(brand.price) if brand.price else None,
        "bao_hanh": brand.warranty,
        "mau_sac_san_pham": brand.color,
    }


class ChatbotService:
    @staticmethod
    async def add_product(user_device_id: uuid.UUID, current_user: User):
        """
        Thêm một sản phẩm mới vào Elasticsearch thông qua Chatbot API.
        Chạy trong background task với session riêng.
        """
        async with async_session() as db:
            user_device = await UserDeviceRepository.get_by_id_with_details(db, user_device_id)
            if not user_device:
                logger.error(f"Không tìm thấy UserDevice với ID: {user_device_id} trong background task.")
                return

            customer_id = str(current_user.id)
            url = f"{CHATBOT_API_BASE_URL}/insert-product-row/{customer_id}"
            product_data = await get_product_data(db, user_device)

            async with httpx.AsyncClient() as client:
                try:
                    response = await client.post(url, json=product_data)
                    response.raise_for_status()
                    logger.info(f"Thêm sản phẩm {user_device.product_code} vào chatbot thành công.")
                except httpx.HTTPStatusError as e:
                    logger.error(f"Lỗi khi thêm sản phẩm vào chatbot: {e.response.text}")
                except Exception as e:
                    logger.error(f"Lỗi không xác định khi thêm sản phẩm vào chatbot: {e}")

    @staticmethod
    async def update_product(user_device_id: uuid.UUID, current_user: User):
        """
        Cập nhật một sản phẩm trong Elasticsearch thông qua Chatbot API.
        Chạy trong background task với session riêng.
        """
        async with async_session() as db:
            user_device = await UserDeviceRepository.get_by_id_with_details(db, user_device_id)
            if not user_device or not user_device.product_code:
                logger.error(f"Không tìm thấy UserDevice hoặc product_code với ID: {user_device_id} trong background task.")
                return

            customer_id = str(current_user.id)
            product_id = user_device.product_code
            url = f"{CHATBOT_API_BASE_URL}/product/{customer_id}/{product_id}"
            product_data = await get_product_data(db, user_device)

            async with httpx.AsyncClient() as client:
                try:
                    response = await client.put(url, json=product_data)
                    response.raise_for_status()
                    logger.info(f"Cập nhật sản phẩm {user_device.product_code} trong chatbot thành công.")
                except httpx.HTTPStatusError as e:
                    logger.error(f"Lỗi khi cập nhật sản phẩm trong chatbot: {e.response.text}")
                except Exception as e:
                    logger.error(f"Lỗi không xác định khi cập nhật sản phẩm trong chatbot: {e}")

    @staticmethod
    async def delete_product(product_code: str, current_user: User):
        """
        Xóa một sản phẩm khỏi Elasticsearch thông qua Chatbot API.
        Sử dụng product_code làm ID sản phẩm.
        """
        customer_id = str(current_user.id)
        product_id = product_code # Sử dụng product_code làm ID
        url = f"{CHATBOT_API_BASE_URL}/product/{customer_id}/{product_id}"

        async with httpx.AsyncClient() as client:
            try:
                response = await client.delete(url)
                response.raise_for_status()
                logger.info(f"Xóa sản phẩm {product_code} khỏi chatbot thành công.")
            except httpx.HTTPStatusError as e:
                logger.error(f"Lỗi khi xóa sản phẩm khỏi chatbot: {e.response.text}")
            except Exception as e:
                logger.error(f"Lỗi không xác định khi xóa sản phẩm khỏi chatbot: {e}")

    @staticmethod
    async def chat_with_bot(thread_id: str, query: str, customer_id: str, llm_provider: str, api_key: str) -> Dict[str, Any]:
        """
        Gửi yêu cầu chat đến chatbot backend.
        """
        url = f"{CHATBOT_API_BASE_URL}/chat/{thread_id}"
        payload = {
            "query": query,
            "customer_id": customer_id,
            "llm_provider": llm_provider,
            "api_key": api_key
        }

        async with httpx.AsyncClient() as client:
            try:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error(f"Lỗi khi chat với bot: {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Lỗi không xác định khi chat với bot: {e}")
                raise

    @staticmethod
    async def add_service(brand_id: uuid.UUID, current_user: User):
        async with async_session() as db:
            brand = await BrandRepository.get_by_id_with_details(db, brand_id)
            if not brand:
                logger.error(f"Không tìm thấy Brand với ID: {brand_id} trong background task.")
                return

            customer_id = str(current_user.id)
            url = f"{CHATBOT_API_BASE_URL}/insert-service-row/{customer_id}"
            service_data = await get_service_data(brand)

            async with httpx.AsyncClient() as client:
                try:
                    response = await client.post(url, json=service_data)
                    response.raise_for_status()
                    logger.info(f"Thêm dịch vụ {service_data.get('ma_dich_vu')} vào chatbot thành công.")
                except httpx.HTTPStatusError as e:
                    logger.error(f"Lỗi khi thêm dịch vụ vào chatbot: {e.response.text}")
                except Exception as e:
                    logger.error(f"Lỗi không xác định khi thêm dịch vụ vào chatbot: {e}")

    @staticmethod
    async def update_service(brand_id: uuid.UUID, current_user: User):
        async with async_session() as db:
            brand = await BrandRepository.get_by_id_with_details(db, brand_id)
            if not brand or not brand.service_code:
                logger.error(f"Không tìm thấy Brand hoặc service_code với ID: {brand_id} trong background task.")
                return

            customer_id = str(current_user.id)
            service_id = brand.service_code
            url = f"{CHATBOT_API_BASE_URL}/service/{customer_id}/{service_id}"
            service_data = await get_service_data(brand)

            async with httpx.AsyncClient() as client:
                try:
                    response = await client.put(url, json=service_data)
                    response.raise_for_status()
                    logger.info(f"Cập nhật dịch vụ {service_id} trong chatbot thành công.")
                except httpx.HTTPStatusError as e:
                    logger.error(f"Lỗi khi cập nhật dịch vụ trong chatbot: {e.response.text}")
                except Exception as e:
                    logger.error(f"Lỗi không xác định khi cập nhật dịch vụ trong chatbot: {e}")

    @staticmethod
    async def delete_service(service_code: str, current_user: User):
        customer_id = str(current_user.id)
        url = f"{CHATBOT_API_BASE_URL}/service/{customer_id}/{service_code}"

        async with httpx.AsyncClient() as client:
            try:
                response = await client.delete(url)
                response.raise_for_status()
                logger.info(f"Xóa dịch vụ {service_code} khỏi chatbot thành công.")
            except httpx.HTTPStatusError as e:
                logger.error(f"Lỗi khi xóa dịch vụ khỏi chatbot: {e.response.text}")
            except Exception as e:
                logger.error(f"Lỗi không xác định khi xóa dịch vụ khỏi chatbot: {e}")