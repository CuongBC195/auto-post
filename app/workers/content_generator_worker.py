import asyncio
from datetime import datetime
from typing import List

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.models.media_asset import MediaAsset
from app.models.platform_post_media_asset import platform_post_media_asset
from app.models.user import User
from app.services.openai_service import OpenAIService

# Thêm import websocket
from fastapi import WebSocket
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
try:
    from app.controllers.websocket_controller import active_connections
except ImportError:
    active_connections = []

import httpx
import traceback

CHECK_INTERVAL_SECONDS = 60  # quét mỗi phút


async def _generate_for_platform_post(pp: PlatformPost, db) -> None:
    """Gọi OpenAI sinh nội dung cho một PlatformPost."""
    try:
        # Lấy media_asset_id từ bảng liên kết
        stmt = select(platform_post_media_asset.c.media_asset_id).where(
            platform_post_media_asset.c.platform_post_id == pp.id
        )
        result = await db.execute(stmt)
        media_asset_id = result.scalar_one_or_none()
        if not media_asset_id:
            pp.status = "failed"
            pp.generated_content = "Không tìm thấy media asset liên kết."
            return
        # Lấy media asset
        media_asset = await db.get(MediaAsset, media_asset_id)
        if not media_asset or not media_asset.prompt_for_content:
            pp.status = "failed"
            pp.generated_content = "Không có prompt cho media asset."
            return
        # Lấy user từ media_asset
        user = await db.get(User, media_asset.user_id)
        # Lấy system prompt gốc
        system_prompt = user.custom_system_prompt if user and user.custom_system_prompt else None
        # Nối thêm brand_name và posting_purpose nếu có
        if media_asset.brand_name:
            if system_prompt:
                system_prompt += f"\n[Brand]: {media_asset.brand_name}"
            else:
                system_prompt = f"[Brand]: {media_asset.brand_name}"
        if media_asset.posting_purpose:
            if system_prompt:
                system_prompt += f"\n[Posting Purpose]: {media_asset.posting_purpose}"
            else:
                system_prompt = f"[Posting Purpose]: {media_asset.posting_purpose}"
        pp.status = "generating"
        await db.flush()
        generated = await OpenAIService.generate_content(
            prompt=media_asset.prompt_for_content,
            platform=pp.platform,
            platform_specific_data=pp.platform_specific_data,
            custom_system_prompt=system_prompt,
        )
        pp.generated_content = generated if pp.platform != "youtube" else None
        pp.status = "ready"
        # --- Nếu là YouTube, parse JSON và lưu vào youtube_metadata ---
        if pp.platform == "youtube":
            import json
            from app.models.youtube_metadata import YouTubeMetadata, YouTubeContentType
            try:
                metadata = generated
            except Exception:
                # Nếu lỗi parse, lưu vào description
                metadata = {"title": "Untitled", "description": generated, "tags": [], "privacy_status": "public", "content_type": "regular", "shorts_hashtags": []}
            title = metadata.get("title") or "Untitled"
            description = metadata.get("description") or ""
            tags = metadata.get("tags") or []
            privacy_status = metadata.get("privacy_status") or "public"
            content_type = metadata.get("content_type") or "regular"
            shorts_hashtags = metadata.get("shorts_hashtags") or []
            # Kiểm tra đã có metadata chưa
            existing_metadata = await db.get(YouTubeMetadata, pp.id)
            if not existing_metadata:
                new_metadata = YouTubeMetadata(
                    platform_post_id=pp.id,
                    title=title,
                    description=description,
                    tags=tags,
                    privacy_status=privacy_status,
                    content_type=YouTubeContentType(content_type),
                    shorts_hashtags=shorts_hashtags
                )
                db.add(new_metadata)
            else:
                existing_metadata.title = title
                existing_metadata.description = description
                existing_metadata.tags = tags
                existing_metadata.privacy_status = privacy_status
                existing_metadata.content_type = YouTubeContentType(content_type)
                existing_metadata.shorts_hashtags = shorts_hashtags
                existing_metadata.updated_at = datetime.utcnow()
        # Sau khi sinh nội dung xong, gửi dữ liệu post_platform cho websocket qua HTTP
        data_to_send = {
            "id": str(pp.id),
            "platform": pp.platform,
            "status": pp.status,
            "generated_content": pp.generated_content,
            "scheduled_at": str(pp.scheduled_at) if pp.scheduled_at else None,
            # Thêm các trường khác nếu cần
        }
        await notify_websocket(data_to_send)
    except Exception as e:
        pp.status = "failed"
        pp.generated_content = f"Error: {e}"


async def notify_websocket(data_to_send):
    url = "http://localhost:8000/api/v1/websocket/push-to-websocket"  # Đúng với prefix router của bạn
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(url, json=data_to_send, timeout=5)
            print("Kết quả gửi websocket:", resp.status_code, resp.text)
        except Exception as e:
            print(f"Lỗi gửi websocket notify: {e}")
            traceback.print_exc()


async def worker_loop() -> None:
    """Vòng lặp chính: quét bản ghi cần sinh nội dung."""
    while True:
        async with async_session() as db:
            try:
                now = datetime.utcnow()
                stmt = select(PlatformPost).where(
                    PlatformPost.status == "scheduled",
                    PlatformPost.scheduled_at is not None
                )
                result = await db.execute(stmt)
                to_process: List[PlatformPost] = result.scalars().all()

                for pp in to_process:
                    await _generate_for_platform_post(pp, db)

                await db.commit()
            except SQLAlchemyError:
                await db.rollback()
            except Exception:
                # log nếu cần
                pass

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


async def main() -> None:
    """Hàm main chạy chính"""
    print("Worker content generator is starting...")
    await worker_loop()


if __name__ == "__main__":
    asyncio.run(main())  # ✅ chạy đúng coroutine
