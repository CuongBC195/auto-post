import asyncio
import traceback
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from celery import chain, group
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.celery_app import celery_app
from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.models.media_asset import MediaAsset
from app.models.platform_post_media_asset import platform_post_media_asset
from app.services.publishing_service import PublishingService
from app.services.facebook_acc_service import FacebookService
from app.services.instagram_acc_service import InstagramService
from app.services.youtube_acc_service import YouTubeService
from app.services.file_storage_service import FileStorageService

@celery_app.task(name="publish_scheduled_posts")
def publish_scheduled_posts():
    """
    Task Celery để kiểm tra và đăng các bài viết đã lên lịch
    """
    # Sử dụng asyncio để chạy các hàm async trong task Celery
    loop = asyncio.get_event_loop()
    try:
        return loop.run_until_complete(_publish_scheduled_posts())
    except Exception as e:
        print(f"Error in publish_scheduled_posts task: {e}")
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

async def _publish_scheduled_posts():
    """
    Hàm async để kiểm tra và đăng các bài viết đã lên lịch
    """
    published_count = 0
    error_count = 0
    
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
                return {"status": "success", "message": "No posts to publish", "published": 0, "errors": 0}
            
            print(f"Found {len(to_publish)} posts to publish.")

            for pp in to_publish:
                try:
                    # Sử dụng chuỗi tác vụ để xử lý từng bước của quá trình đăng bài
                    task_chain = chain(
                        prepare_media_for_post.s(str(pp.id), str(pp.user_id)),
                        call_platform_api.s(),
                        update_post_status.s()
                    )
                    task_chain.apply_async()
                    published_count += 1
                except Exception as e:
                    print(f"Error scheduling post {pp.id} from Celery task: {e}")
                    error_count += 1
            
            return {
                "status": "success", 
                "message": f"Scheduled {published_count} posts with {error_count} errors",
                "published": published_count,
                "errors": error_count
            }
                
        except SQLAlchemyError as e:
            print(f"SQLAlchemyError in Celery task: {e}")
            traceback.print_exc()
            await db.rollback()
            return {"status": "error", "message": f"Database error: {str(e)}"}
        except Exception as e:
            print(f"Generic exception in Celery task: {e}")
            traceback.print_exc()
            await db.rollback()
            return {"status": "error", "message": f"Unexpected error: {str(e)}"}

@celery_app.task(name="publish_single_post")
def publish_single_post(post_id: str, user_id: str):
    """
    Task Celery để đăng một bài viết cụ thể
    """
    try:
        # Sử dụng chuỗi tác vụ để xử lý từng bước của quá trình đăng bài
        task_chain = chain(
            prepare_media_for_post.s(post_id, user_id),
            call_platform_api.s(),
            update_post_status.s()
        )
        result = task_chain.apply_async()
        return {"status": "success", "message": f"Post {post_id} scheduled for publishing", "task_id": result.id}
    except Exception as e:
        print(f"Error in publish_single_post task: {e}")
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

async def _publish_single_post(post_id: str, user_id: str):
    """
    Hàm async để đăng một bài viết cụ thể (phiên bản cũ, giữ lại để tham khảo)
    """
    async with async_session() as db:
        try:
            await PublishingService.publish_post(db, post_id, user_id)
            return {"status": "success", "message": f"Post {post_id} published successfully"}
        except Exception as e:
            print(f"Error publishing post {post_id} for user {user_id}: {e}")
            traceback.print_exc()
            return {"status": "error", "message": str(e)}

@celery_app.task(name="prepare_media_for_post", bind=True)
def prepare_media_for_post(self, post_id: str, user_id: str):
    """
    Task Celery để chuẩn bị media cho bài đăng (tải lên cloud nếu cần)
    """
    task_id = self.request.id
    print(f"[Task {task_id}] Preparing media for post {post_id}")
    
    loop = asyncio.get_event_loop()
    try:
        result = loop.run_until_complete(_prepare_media_for_post(post_id, user_id))
        print(f"[Task {task_id}] Media preparation completed for post {post_id}")
        return {"post_id": post_id, "user_id": user_id, "media_info": result}
    except Exception as e:
        print(f"[Task {task_id}] Error preparing media for post {post_id}: {e}")
        traceback.print_exc()
        # Cập nhật trạng thái thất bại
        loop.run_until_complete(_update_post_status_failed(post_id, user_id, str(e)))
        raise e

async def _prepare_media_for_post(post_id: str, user_id: str):
    """
    Hàm async để chuẩn bị media cho bài đăng
    """
    async with async_session() as db:
        try:
            # Lấy thông tin platform_post
            stmt = select(PlatformPost).where(PlatformPost.id == post_id)
            result = await db.execute(stmt)
            platform_post = result.scalars().first()
            
            if not platform_post:
                raise ValueError(f"Platform post {post_id} not found")
            
            # Lấy media_asset_id từ bảng liên kết
            stmt_link = select(platform_post_media_asset.c.media_asset_id).where(
                platform_post_media_asset.c.platform_post_id == post_id
            )
            result_link = await db.execute(stmt_link)
            media_asset_id = result_link.scalar_one_or_none()
            
            if not media_asset_id:
                # Không có media, chỉ có nội dung văn bản
                return {"has_media": False, "content": platform_post.generated_content}
            
            # Lấy thông tin media asset
            media_asset = await db.get(MediaAsset, media_asset_id)
            if not media_asset:
                raise ValueError(f"Media asset {media_asset_id} not found")
            
            # Trả về thông tin media đã chuẩn bị
            return {
                "has_media": True,
                "media_asset_id": str(media_asset_id),
                "file_type": media_asset.file_type,
                "urls": InstagramService._extract_urls(media_asset.url),
                "content": platform_post.generated_content
            }
            
        except Exception as e:
            print(f"Error preparing media for post {post_id}: {e}")
            traceback.print_exc()
            await db.rollback()
            raise e

@celery_app.task(name="call_platform_api", bind=True)
def call_platform_api(self, media_info):
    """
    Task Celery để gọi API của nền tảng mạng xã hội
    """
    task_id = self.request.id
    post_id = media_info.get("post_id")
    user_id = media_info.get("user_id")
    
    print(f"[Task {task_id}] Calling platform API for post {post_id}")
    
    loop = asyncio.get_event_loop()
    try:
        result = loop.run_until_complete(_call_platform_api(post_id, user_id))
        print(f"[Task {task_id}] Platform API call completed for post {post_id}")
        return {"post_id": post_id, "user_id": user_id, "api_result": result}
    except Exception as e:
        print(f"[Task {task_id}] Error calling platform API for post {post_id}: {e}")
        traceback.print_exc()
        # Cập nhật trạng thái thất bại
        loop.run_until_complete(_update_post_status_failed(post_id, user_id, str(e)))
        raise e

async def _call_platform_api(post_id: str, user_id: str):
    """
    Hàm async để gọi API của nền tảng mạng xã hội
    """
    async with async_session() as db:
        try:
            # Lấy thông tin platform_post
            stmt = select(PlatformPost).where(PlatformPost.id == post_id)
            result = await db.execute(stmt)
            platform_post = result.scalars().first()
            
            if not platform_post:
                raise ValueError(f"Platform post {post_id} not found")
            
            # Gọi API tương ứng với nền tảng
            if platform_post.platform == "facebook":
                result = await FacebookService.publish_platform_post(db, post_id)
            elif platform_post.platform == "instagram":
                result = await InstagramService.publish_platform_post(db, post_id)
            elif platform_post.platform == "youtube":
                result = await YouTubeService.publish_platform_post(db, post_id)
            else:
                raise ValueError(f"Unsupported platform: {platform_post.platform}")
            
            return result
            
        except Exception as e:
            print(f"Error calling platform API for post {post_id}: {e}")
            traceback.print_exc()
            await db.rollback()
            raise e

@celery_app.task(name="update_post_status", bind=True)
def update_post_status(self, api_result):
    """
    Task Celery để cập nhật trạng thái bài đăng sau khi đăng
    """
    task_id = self.request.id
    post_id = api_result.get("post_id")
    user_id = api_result.get("user_id")
    
    print(f"[Task {task_id}] Updating status for post {post_id}")
    
    loop = asyncio.get_event_loop()
    try:
        result = loop.run_until_complete(_update_post_status(post_id, user_id, api_result))
        print(f"[Task {task_id}] Status update completed for post {post_id}")
        return result
    except Exception as e:
        print(f"[Task {task_id}] Error updating status for post {post_id}: {e}")
        traceback.print_exc()
        # Trạng thái đã được cập nhật trong _call_platform_api nếu có lỗi
        return {"status": "error", "message": str(e)}

async def _update_post_status(post_id: str, user_id: str, api_result: dict):
    """
    Hàm async để cập nhật trạng thái bài đăng sau khi đăng
    """
    # Trạng thái đã được cập nhật trong các service tương ứng
    # Hàm này chỉ để ghi log và trả về kết quả
    return {
        "status": "success",
        "message": f"Post {post_id} published successfully",
        "post_id": post_id,
        "user_id": user_id,
        "platform_result": api_result.get("api_result")
    }

async def _update_post_status_failed(post_id: str, user_id: str, error_message: str):
    """
    Hàm async để cập nhật trạng thái thất bại cho bài đăng
    """
    async with async_session() as db:
        try:
            # Lấy thông tin platform_post
            stmt = select(PlatformPost).where(PlatformPost.id == post_id)
            result = await db.execute(stmt)
            platform_post = result.scalars().first()
            
            if not platform_post:
                print(f"Cannot update status: Platform post {post_id} not found")
                return
            
            # Cập nhật trạng thái thất bại
            platform_post.status = "failed"
            platform_post.platform_specific_data = platform_post.platform_specific_data or {}
            platform_post.platform_specific_data["error"] = error_message
            platform_post.updated_at = datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
            
            await db.commit()
            print(f"Updated post {post_id} status to failed: {error_message}")
            
        except Exception as e:
            print(f"Error updating post status to failed: {e}")
            traceback.print_exc()
            await db.rollback()

def _process_post_publishing(post_id: str, user_id: str):
    """
    Hàm để xử lý quy trình đăng bài, có thể được gọi từ API hoặc các tác vụ khác
    """
    task_chain = chain(
        prepare_media_for_post.s(post_id, user_id),
        call_platform_api.s(),
        update_post_status.s()
    )
    return task_chain.apply_async()