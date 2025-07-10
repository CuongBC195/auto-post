"""
content_publisher_tasks.py
Quản lý pipeline đăng bài đa nền tảng bằng Celery + SQLAlchemy (async).
Đảm bảo:
- Không còn lỗi “Future attached to a different loop”.
- Lỗi publish được commit vào DB, task hiển thị FAILED trên Flower.
- Thiếu MediaAsset → fallback text-only, không crash.
"""

import asyncio
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

from celery import chain
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.celery_app import celery_app
from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.models.media_asset import MediaAsset
from app.models.platform_post_media_asset import platform_post_media_asset
from app.services.facebook_acc_service import FacebookService
from app.services.instagram_acc_service import InstagramService
from app.services.youtube_acc_service import YouTubeService

# ============================================================
# Helper
# ============================================================

def _get_loop() -> asyncio.AbstractEventLoop:
    """Luôn dùng cùng event-loop mặc định của worker."""
    try:
        return asyncio.get_event_loop()
    except RuntimeError:  # no loop yet
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop


# ============================================================
# 1. Quét & xếp bài đã schedule
# ============================================================

@celery_app.task(name="publish_scheduled_posts")
def publish_scheduled_posts():
    """
    Celery task: tìm các post đã đến giờ & xếp chain xử lý chúng.
    """
    loop = _get_loop()
    try:
        return loop.run_until_complete(_publish_scheduled_posts())
    except Exception as e:
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


async def _publish_scheduled_posts():
    published, errors = 0, 0

    async with async_session() as db:
        now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        stmt = select(PlatformPost).where(
            PlatformPost.status == "ready",
            PlatformPost.scheduled_at != None,
            PlatformPost.scheduled_at <= now,
        )
        posts = (await db.execute(stmt)).scalars().all()

        if not posts:
            return {"status": "success", "message": "No posts", "published": 0, "errors": 0}

        print(f"[Scheduler] Found {len(posts)} posts to publish")

        for pp in posts:
            try:
                chain(
                    prepare_media_for_post.s(str(pp.id), str(pp.user_id)),
                    call_platform_api.s(),
                    update_post_status.s(),
                ).apply_async(queue="default")
                published += 1
            except Exception as e:
                print(f"[Scheduler] Error scheduling {pp.id}: {e}")
                errors += 1

        return {
            "status": "success",
            "message": f"Scheduled {published} posts with {errors} errors",
            "published": published,
            "errors": errors,
        }


# ============================================================
# 2. Đăng 1 bài lẻ
# ============================================================

@celery_app.task(name="publish_single_post")
def publish_single_post(post_id: str, user_id: str):
    """
    Xếp chain publish cho 1 post cụ thể.
    """
    try:
        res = chain(
            prepare_media_for_post.s(post_id, user_id),
            call_platform_api.s(),
            update_post_status.s(),
        ).apply_async(queue="default")
        return {"status": "success", "task_id": res.id}
    except Exception as e:
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


# ============================================================
# 3. Prepare media
# ============================================================

@celery_app.task(name="prepare_media_for_post", bind=True)
def prepare_media_for_post(self, post_id: str, user_id: str):
    loop = _get_loop()
    tid = self.request.id
    print(f"[{tid}] Preparing media for post {post_id}")

    try:
        result = loop.run_until_complete(_prepare_media_for_post(post_id, user_id))
        return {"post_id": post_id, "user_id": user_id, "media_info": result}
    except Exception as e:
        loop.run_until_complete(_update_post_status_failed(post_id, user_id, str(e)))
        raise


async def _prepare_media_for_post(post_id: str, user_id: str):
    """
    - Retry 1 lần nếu MediaAsset chưa commit.
    - Thiếu asset ⇒ fallback text-only, không raise.
    """
    async with async_session() as db:
        # Lấy PlatformPost
        stmt = select(PlatformPost).where(PlatformPost.id == post_id)
        platform_post = (await db.execute(stmt)).scalars().first()
        if not platform_post:
            raise ValueError(f"Platform post {post_id} not found")

        # Lấy media_asset_id
        stmt_link = select(platform_post_media_asset.c.media_asset_id).where(
            platform_post_media_asset.c.platform_post_id == post_id
        )
        media_asset_id = (await db.execute(stmt_link)).scalar_one_or_none()

        # Không có media → text-only
        if not media_asset_id:
            return {"has_media": False, "content": platform_post.generated_content}

        # Thử lấy MediaAsset + retry
        media_asset = await db.get(MediaAsset, media_asset_id)
        if not media_asset:
            await asyncio.sleep(0.4)
            await db.expire_all()
            media_asset = await db.get(MediaAsset, media_asset_id)

        if not media_asset:
            print(f"[WARN] Media asset {media_asset_id} missing → post {post_id} text-only")
            return {"has_media": False, "content": platform_post.generated_content}

        return {
            "has_media": True,
            "media_asset_id": str(media_asset_id),
            "file_type": media_asset.file_type,
            "urls": InstagramService._extract_urls(media_asset.url),
            "content": platform_post.generated_content,
        }


# ============================================================
# 4. Call platform API
# ============================================================

@celery_app.task(name="call_platform_api", bind=True, max_retries=0)
def call_platform_api(self, media_info):
    loop = _get_loop()
    tid = self.request.id
    post_id = media_info["post_id"]
    user_id = media_info["user_id"]
    print(f"[{tid}] Calling platform API for post {post_id}")

    try:
        res = loop.run_until_complete(_call_platform_api(post_id, user_id))

        # Nếu API báo lỗi → raise để Celery mark FAILED
        if res.get("status") == "error":
            raise RuntimeError(res.get("message", "Unknown error"))

        return {"post_id": post_id, "user_id": user_id, "api_result": res}

    except Exception as e:
        err_msg = str(e)
        print(f"[{tid}] API error {post_id}: {err_msg}")
        loop.run_until_complete(_update_post_status_failed(post_id, user_id, err_msg))
        raise


async def _call_platform_api(post_id: str, user_id: str):
    async with async_session() as db:
        try:
            # Lấy PlatformPost
            stmt = select(PlatformPost).where(PlatformPost.id == post_id)
            platform_post = (await db.execute(stmt)).scalars().first()
            if not platform_post:
                raise ValueError(f"Platform post {post_id} not found")

            # Gọi API tương ứng
            if platform_post.platform == "facebook":
                api_res = await FacebookService.publish_platform_post(db, post_id)
            elif platform_post.platform == "instagram":
                api_res = await InstagramService.publish_platform_post(db, post_id)
            elif platform_post.platform == "youtube":
                api_res = await YouTubeService.publish_platform_post(db, post_id)
            else:
                raise ValueError(f"Unsupported platform: {platform_post.platform}")

            await db.commit()
            return {"status": "ok", "result": api_res}

        except Exception as e:
            err = str(e)
            platform_post.status = "failed"
            platform_post.post_url = f"Error: {err}"
            platform_post.platform_specific_data = (platform_post.platform_specific_data or {}) | {"error": err}
            platform_post.updated_at = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
            await db.commit()
            return {"status": "error", "message": err}


# ============================================================
# 5. Update post status (log-only)
# ============================================================

@celery_app.task(name="update_post_status", bind=True)
def update_post_status(self, api_result):
    loop = _get_loop()
    tid = self.request.id
    post_id = api_result["post_id"]
    print(f"[{tid}] Updating status for {post_id}")

    try:
        return loop.run_until_complete(_update_post_status(post_id, api_result))
    except Exception as e:
        traceback.print_exc()
        return {"status": "error", "message": str(e)}


async def _update_post_status(post_id: str, api_result: dict):
    return {
        "status": "success",
        "message": f"Post {post_id} published successfully",
        "platform_result": api_result.get("api_result"),
    }


# ============================================================
# 6. Update FAILED helper
# ============================================================

async def _update_post_status_failed(post_id: str, user_id: str, error_message: str):
    async with async_session() as db:
        stmt = select(PlatformPost).where(PlatformPost.id == post_id)
        platform_post = (await db.execute(stmt)).scalars().first()
        if not platform_post:
            return

        platform_post.status = "failed"
        platform_post.post_url = f"Error: {error_message}"
        platform_post.platform_specific_data = (platform_post.platform_specific_data or {}) | {"error": error_message}
        platform_post.updated_at = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        await db.commit()


# ============================================================
# 7. API tiện ích (nếu cần)
# ============================================================

def _process_post_publishing(post_id: str, user_id: str):
    """
    Gọi hàm này từ API HTTP nếu muốn trigger publish ngay.
    """
    return chain(
        prepare_media_for_post.s(post_id, user_id),
        call_platform_api.s(),
        update_post_status.s(),
    ).apply_async(queue="default")
