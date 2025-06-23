from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.services.Service_Impl.scheduled_video_service import schedule_platform_post
from datetime import datetime
from typing import Optional, List, Dict, Union
import traceback
from app.services.openai_service import OpenAIService
router = APIRouter()
from zoneinfo import ZoneInfo
from app.services.openai_service import OpenAIService
from app.models.youtube_metadata import YouTubeMetadata, YouTubeContentType
@router.post("/generate-preview")
async def generate_preview(
    prompt: str = Body(..., description="Prompt nội dung người dùng nhập"),
    platform: str = Body(..., description="Nền tảng muốn đăng (facebook, instagram, youtube...)"),
    platform_specific_data: Optional[dict] = Body(None, description="Dữ liệu đặc thù nền tảng (hashtag, call to action...)"),
    brand_name: Optional[str] = Body(None, description="Tên thương hiệu"),
    posting_purpose: Optional[str] = Body(None, description="Mục đích đăng bài"),
    current_user=Depends(get_current_user)
):
    """
    Sinh nội dung từ prompt để người dùng xem trước. Không lưu vào DB.
    """
    try:
        user_prompt = current_user.custom_system_prompt if current_user.custom_system_prompt else None

        content = await OpenAIService.generate_content(
            prompt=prompt,
            platform=platform,
            platform_specific_data=platform_specific_data,
            brand_name=brand_name,
            posting_purpose=posting_purpose,
            custom_system_prompt=user_prompt
        )

        return {"preview": content}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi sinh nội dung: {e}")

@router.post("/schedule-post")
async def schedule_post(
    prompt: str = Body(...),
    platform: str = Body(...),
    preview_content: str = Body(...),
    media_asset_id: str = Body(...),
    social_account_id: str = Body(..., description="ID tài khoản mạng xã hội dùng để đăng bài"),
    scheduled_at: datetime = Body(...),
    platform_specific_data: Optional[dict] = Body(None),
    brand_name: Optional[str] = Body(None),
    posting_purpose: Optional[str] = Body(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        scheduled_at = scheduled_at.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)

        # ✅ Lấy media asset và cập nhật thông tin
        from app.models.media_asset import MediaAsset
        media_asset = await db.get(MediaAsset, media_asset_id)
        if not media_asset or media_asset.user_id != current_user.id:
            raise HTTPException(status_code=404, detail="Media asset không tồn tại hoặc không thuộc về bạn.")

        media_asset.prompt_for_content = prompt
        if brand_name:
            media_asset.brand_name = brand_name
        if posting_purpose:
            media_asset.posting_purpose = posting_purpose
        media_asset.updated_at = datetime.utcnow()
        db.add(media_asset)
        await db.flush()

        # ✅ Tạo platform post
        from app.models.platform_post import PlatformPost
        platform_post = PlatformPost(
            social_account_id=social_account_id,
            platform=platform,
            platform_specific_data=platform_specific_data,
            scheduled_at=scheduled_at,
            generated_content=preview_content if platform.lower() != "youtube" else None,
            status="ready"
        )
        db.add(platform_post)
        await db.flush()

        # ✅ Liên kết asset ↔ post
        from app.models.platform_post_media_asset import platform_post_media_asset
        await db.execute(
            platform_post_media_asset.insert().values(
                platform_post_id=platform_post.id,
                media_asset_id=media_asset.id
            )
        )

        # ✅ Nếu là YouTube, sinh và lưu metadata
        if platform.lower() == "youtube":
            try:
                generated_metadata = await OpenAIService.generate_content(
                    prompt=prompt,
                    platform=platform,
                    platform_specific_data=platform_specific_data,
                    brand_name=brand_name,
                    posting_purpose=posting_purpose,
                    custom_system_prompt=current_user.custom_system_prompt
                )

                # Fallback nếu response không hợp lệ
                if not isinstance(generated_metadata, dict):
                    generated_metadata = {
                        "title": "Untitled",
                        "description": preview_content,
                        "tags": [],
                        "privacy_status": "public",
                        "content_type": "regular",
                        "shorts_hashtags": []
                    }

                # Insert hoặc update metadata
                existing_metadata = await db.get(YouTubeMetadata, platform_post.id)
                if not existing_metadata:
                    db.add(YouTubeMetadata(
                        platform_post_id=platform_post.id,
                        title=generated_metadata.get("title", "Untitled"),
                        description=generated_metadata.get("description", ""),
                        tags=generated_metadata.get("tags", []),
                        privacy_status=generated_metadata.get("privacy_status", "public"),
                        content_type=YouTubeContentType(generated_metadata.get("content_type", "regular")),
                        shorts_hashtags=generated_metadata.get("shorts_hashtags", [])
                    ))
                else:
                    existing_metadata.title = generated_metadata.get("title", "Untitled")
                    existing_metadata.description = generated_metadata.get("description", "")
                    existing_metadata.tags = generated_metadata.get("tags", [])
                    existing_metadata.privacy_status = generated_metadata.get("privacy_status", "public")
                    existing_metadata.content_type = YouTubeContentType(generated_metadata.get("content_type", "regular"))
                    existing_metadata.shorts_hashtags = generated_metadata.get("shorts_hashtags", [])
                    existing_metadata.updated_at = datetime.utcnow()
            except Exception as youtube_error:
                traceback.print_exc()
                raise HTTPException(status_code=500, detail=f"Lỗi khi sinh metadata cho YouTube: {youtube_error}")

        await db.commit()
        return {
            "message": "Đã đặt lịch thành công.",
            "post_id": platform_post.id
        }

    except Exception as e:
        await db.rollback()
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi đặt lịch: {e}")



@router.post("/schedule", status_code=status.HTTP_201_CREATED)
async def schedule_post(
    body: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Đặt lịch đăng bài lên nền tảng.
    Body: {
        "media_asset_id": str,
        "social_account_id": str,
        "platform": str,
        "scheduled_at": str (ISO format),
        "platform_specific_data": dict
    }
    """
    try:
        scheduled_at = datetime.fromisoformat(body["scheduled_at"])
        platform_post = await schedule_platform_post(
            db=db,
            media_asset_id=body["media_asset_id"],
            social_account_id=body["social_account_id"],
            platform=body["platform"],
            scheduled_at=scheduled_at,
            platform_specific_data=body.get("platform_specific_data", {}),
            current_user_id=current_user.id
        )
        return {
            "platform_post_id": str(platform_post.id),
            "status": platform_post.status,
            "scheduled_at": platform_post.scheduled_at,
            "message": "Đã tạo lịch đăng bài thành công"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {e}")
