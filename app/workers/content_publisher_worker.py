import asyncio
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.services.publishing_service import PublishingService
from zoneinfo import ZoneInfo
import traceback

CHECK_INTERVAL_SECONDS = 10  # quét mỗi 10 giây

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
                
                if not to_publish:
                    # print("No posts to publish, waiting...")
                    pass
                else:
                    print(f"Found {len(to_publish)} posts to publish.")

                for pp in to_publish:
                    try:
                        # Sử dụng user_id từ bài đăng để gọi PublishingService
                        await PublishingService.publish_post(db, pp.id, pp.user_id)
                    except Exception as e:
                        # Lỗi đã được xử lý bên trong publish_post, ở đây chỉ cần ghi log
                        print(f"Error publishing post {pp.id} from worker. Error already handled. Details: {e}")
                
                # Không cần commit ở đây nữa vì mỗi lần publish_post đã tự commit
                
            except SQLAlchemyError as e:
                print(f"SQLAlchemyError in worker loop: {e}")
                traceback.print_exc()
                await db.rollback()
            except Exception as e:
                print(f"Generic exception in worker loop: {e}")
                traceback.print_exc()
                await db.rollback()
                
        await asyncio.sleep(CHECK_INTERVAL_SECONDS)

async def main() -> None:
    """Hàm main chạy chính"""
    print("Worker post publisher is starting...")
    await worker_loop()


if __name__ == "__main__":
    asyncio.run(main())