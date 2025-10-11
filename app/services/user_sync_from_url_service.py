import httpx
import re
from typing import Dict, Any, List, Optional
from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from app.repositories.user_sync_url_repository import UserSyncUrlRepository
from app.repositories.device_info_repository import DeviceInfoRepository
from app.repositories.device_storage_repository import DeviceStorageRepository
from app.repositories.color_repository import ColorRepository
from app.repositories.user_device_from_url_repository import UserDeviceFromUrlRepository
from app.dto.device_info_dto import DeviceInfoCreate
from app.models.user import User
from app.database.database import async_session
from app.configs.settings import settings
from app.services.chatbot_service import get_product_data


class UserSyncFromUrlService:
    @staticmethod
    def _append_query_param(url: str, key: str, value: str) -> str:
        if "?" in url:
            return f"{url}&{key}={value}"
        return f"{url}?{key}={value}"

    @staticmethod
    def _parse_capacity_to_gb(storage_str: Optional[str]) -> Optional[int]:
        if not storage_str:
            return None
        s = str(storage_str).strip().upper()
        match = re.search(r"(\d+(?:\.\d+)?)", s)
        if not match:
            return None
        num = float(match.group(1))
        if "TB" in s:
            return int(num * 1024)
        return int(num)

    @staticmethod
    def _to_float(v) -> Optional[float]:
        try:
            if v is None:
                return None
            s = str(v).strip().replace(",", "")
            return float(s)
        except Exception:
            return None

    @staticmethod
    def _to_int(v) -> int:
        try:
            if v is None:
                return 0
            return int(float(str(v).strip()))
        except Exception:
            return 0

    @staticmethod
    async def _bg_add_product_to_chatbot(entity_id: uuid.UUID, user_id: uuid.UUID):
        """
        Background task: add product from user_devices_from_url to Chatbot.
        """
        from app.repositories.user_repository import UserRepository
        async with async_session() as db:
            entity = await UserDeviceFromUrlRepository.get_by_id_with_details(db, entity_id)
            if not entity:
                return
            user = await UserRepository.get_by_id(db, user_id)
            if not user:
                return
            customer_id = str(user.id)
            url = f"{settings.CHATBOT_API_BASE_URL}/insert-product-row/{customer_id}"
            product_data = await get_product_data(db, entity)
            async with httpx.AsyncClient() as client:
                try:
                    await client.post(url, json=product_data)
                except Exception:
                    pass

    @staticmethod
    async def _bg_update_product_to_chatbot(entity_id: uuid.UUID, user_id: uuid.UUID):
        """
        Background task: update product from user_devices_from_url in Chatbot.
        """
        from app.repositories.user_repository import UserRepository
        async with async_session() as db:
            entity = await UserDeviceFromUrlRepository.get_by_id_with_details(db, entity_id)
            if not entity or not entity.product_code:
                return
            user = await UserRepository.get_by_id(db, user_id)
            if not user:
                return
            customer_id = str(user.id)
            product_id = entity.product_code
            url = f"{settings.CHATBOT_API_BASE_URL}/product/{customer_id}/{product_id}"
            product_data = await get_product_data(db, entity)
            async with httpx.AsyncClient() as client:
                try:
                    await client.put(url, json=product_data)
                except Exception:
                    pass

    @staticmethod
    async def sync_devices(
        db: AsyncSession,
        user: User,
        updated_today: bool = False,
        background_tasks: Optional[BackgroundTasks] = None,
    ) -> Dict[str, Any]:
        """
        Fetch devices from user's sync URL and upsert into user_devices.
        Does not require DB migrations. Uses existing tables and services.
        """
        record = await UserSyncUrlRepository.get_by_user_id(db, user.id, only_active=True)
        if not record or not record.url:
            raise ValueError("Chưa cấu hình hoặc đã vô hiệu hoá sync URL cho tài khoản này")

        fetch_url = record.url
        if updated_today:
            fetch_url = UserSyncFromUrlService._append_query_param(fetch_url, "updated_today", "true")

        created = updated = skipped = 0
        errors: List[str] = []

        # Determine user scoping behavior (admin -> system scope)
        is_admin = getattr(user, "is_admin", False) or getattr(user, "role", "").lower() == "admin" or getattr(user, "is_superuser", False)
        user_scope_id = None if is_admin else user.id

        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.get(fetch_url)
            resp.raise_for_status()
            payload = resp.json()

        items = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            raise ValueError("Phản hồi API không hợp lệ: thiếu trường 'data' dạng mảng")

        for idx, item in enumerate(items, start=1):
            try:
                # Map fields from incoming JSON
                model_name = (item.get("device_name") or item.get("model") or "").strip()
                if not model_name:
                    skipped += 1
                    continue

                color_name = (item.get("color") or "").strip() or None
                storage_str = item.get("device_storage")
                product_code = (item.get("product_code") or "").strip() or None
                warranty = (item.get("warranty") or None)
                device_condition = (item.get("device_condition") or "")
                device_type = (item.get("device_type") or "")
                battery_condition = (item.get("battery_condition") or None)
                price = UserSyncFromUrlService._to_float(item.get("price")) or 0.0
                wholesale_price = UserSyncFromUrlService._to_float(item.get("wholesale_price"))
                inventory = UserSyncFromUrlService._to_int(item.get("inventory"))
                notes = item.get("notes")

                # Ensure DeviceInfo
                device_info = await DeviceInfoRepository.get_by_model(db, model_name)
                if not device_info:
                    device_info = await DeviceInfoRepository.create(
                        db,
                        DeviceInfoCreate(
                            model=model_name,
                            brand=None,
                            release_date=None,
                            screen=None,
                            chip_ram=None,
                            camera=None,
                            battery=None,
                            connectivity_os=None,
                            color_english=None,
                            dimensions_weight=None,
                            sensors_health_features=None,
                            warranty=None,
                            user_id=user_scope_id,
                            material_ids=[],
                        ),
                    )

                # Ensure Color and link to DeviceInfo when provided
                color_id = None
                if color_name:
                    color = await ColorRepository.get_by_name(db, color_name, user_scope_id)
                    if not color:
                        color = await ColorRepository.create(db, {"name": color_name, "user_id": user_scope_id})
                    color_id = color.id
                    # Ensure device-color link exists for validation in UserDeviceService
                    existing_link = await ColorRepository.get_device_color_link(db, device_info.id, color_id)
                    if not existing_link:
                        await ColorRepository.create_device_color_link(db, {"device_info_id": device_info.id, "color_id": color_id, "user_id": user_scope_id})

                # Ensure DeviceStorage from storage string
                device_storage_id = None
                capacity_gb = UserSyncFromUrlService._parse_capacity_to_gb(storage_str)
                if capacity_gb is not None:
                    ds = await DeviceStorageRepository.get_by_device_info_id_and_capacity(db, device_info.id, capacity_gb)
                    if not ds:
                        ds = await DeviceStorageRepository.create(db, {"device_info_id": device_info.id, "capacity": capacity_gb, "user_id": user_scope_id})
                    device_storage_id = ds.id

                # Upsert UserDeviceFromUrl
                background_tasks = background_tasks or BackgroundTasks()

                if product_code:
                    existing_from_url = await UserDeviceFromUrlRepository.get_by_product_code_and_user_id(db, product_code, user.id)
                    if existing_from_url:
                        update_data = {
                            "device_info_id": device_info.id,
                            "color_id": color_id,
                            "device_storage_id": device_storage_id,
                            "warranty": warranty,
                            "device_condition": device_condition,
                            "device_type": device_type,
                            "battery_condition": battery_condition,
                            "price": price,
                            "wholesale_price": wholesale_price,
                            "inventory": inventory,
                            "notes": notes,
                        }
                        updated_entity = await UserDeviceFromUrlRepository.update(db, existing_from_url.id, update_data)
                        if updated_entity:
                            background_tasks.add_task(UserSyncFromUrlService._bg_update_product_to_chatbot, updated_entity.id, user.id)
                            updated += 1
                            continue

                create_data = {
                    "user_id": user.id,
                    "sync_url_id": record.id,
                    "device_info_id": device_info.id,
                    "color_id": color_id,
                    "device_storage_id": device_storage_id,
                    "product_code": product_code,
                    "warranty": warranty,
                    "device_condition": device_condition,
                    "device_type": device_type,
                    "battery_condition": battery_condition,
                    "price": price,
                    "wholesale_price": wholesale_price,
                    "inventory": inventory,
                    "notes": notes,
                }
                created_entity = await UserDeviceFromUrlRepository.create(db, create_data)
                background_tasks.add_task(UserSyncFromUrlService._bg_add_product_to_chatbot, created_entity.id, user.id)
                created += 1

            except Exception as e:
                errors.append(f"Dòng {idx}: {str(e)}")

        return {
            "created": created,
            "updated": updated,
            "skipped": skipped,
            "errors": errors,
            "total": len(items),
        }
