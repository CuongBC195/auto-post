import asyncio
from datetime import datetime
from typing import List

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.models.media_asset import MediaAsset
from app.models.platform_post_media_asset import platform_post_media_asset
from app.services.openai_service import OpenAIService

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
        pp.status = "generating"
        await db.flush()
        generated = await OpenAIService.generate_content(
            prompt=media_asset.prompt_for_content,
            platform=pp.platform,
            platform_specific_data=pp.platform_specific_data,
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
    except Exception as e:
        pp.status = "failed"
        pp.generated_content = f"Error: {e}"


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
