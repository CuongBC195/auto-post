import asyncio
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.services.facebook_acc_service import FacebookService
from app.services.instagram_acc_service import InstagramService
from app.services.youtube_acc_service import YouTubeService
from zoneinfo import ZoneInfo
import traceback
CHECK_INTERVAL_SECONDS = 10  # quét mỗi phút

async def _publish_platform_post(pp: PlatformPost, db):
    try:
        if pp.platform == "facebook-reels":
            await FacebookService.publish_platform_post(db, str(pp.id))
        elif pp.platform == "facebook-page":
            await FacebookService.publish_platform_post(db, str(pp.id))
        elif pp.platform == "instagram-reels":
            await InstagramService.publish_platform_post(db, str(pp.id))
        elif pp.platform == "instagram-feed":
            await InstagramService.publish_platform_post(db, str(pp.id))
        elif pp.platform == "youtube":
            await YouTubeService.publish_platform_post(db, str(pp.id))
        # Có thể mở rộng cho các nền tảng khác
    except Exception as e:
        pp.status = "failed"
        pp.platform_specific_data = pp.platform_specific_data or {}
        pp.platform_specific_data["publish_error"] = str(e)
        pp.updated_at = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        print("DEBUG: about to commit after exception in _publish_platform_post")
        await db.commit()
        print("DEBUG: committed after exception in _publish_platform_post")
        print("DEBUG: about to refresh pp after exception in _publish_platform_post")
        await db.refresh(pp)
        print("DEBUG: refreshed pp after exception in _publish_platform_post")

async def worker_loop():
    while True:
        async with async_session() as db:
            try:
                now = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
                stmt = select(PlatformPost).where(
                    PlatformPost.status == "ready",
                    PlatformPost.scheduled_at != None,
                    PlatformPost.scheduled_at <= now
                )
                result = await db.execute(stmt)
                to_publish = result.scalars().all()
                for pp in to_publish:
                    await _publish_platform_post(pp, db)
                print("DEBUG: about to commit in worker_loop")
                await db.commit()
                print("DEBUG: committed in worker_loop")
            except SQLAlchemyError as e:
                print(f"SQLAlchemyError: {e}")
                traceback.print_exc()
                print("DEBUG: about to rollback in SQLAlchemyError")
                await db.rollback()
                print("DEBUG: rolled back in SQLAlchemyError")
            except Exception:
                traceback.print_exc()
                print("DEBUG: about to rollback in Exception")
                await db.rollback()
                print("DEBUG: rolled back in Exception")
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)

async def main() -> None:
    """Hàm main chạy chính"""
    print("Worker post publisher is starting...")
    await worker_loop()


if __name__ == "__main__":
    asyncio.run(main())  # ✅ chạy đúng coroutine