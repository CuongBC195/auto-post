from fastapi import APIRouter, Depends, HTTPException, status, Body,UploadFile, File, Form
from uuid import uuid4
from zoneinfo import ZoneInfo
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.services.Service_Impl.scheduled_video_service import schedule_platform_post
from datetime import datetime
from typing import Optional, List, Dict, Union
import traceback
from app.services.openai_service import OpenAIService
router = APIRouter()
from app.models.media_asset import MediaAsset
from app.models.platform_post import PlatformPost
from app.models.platform_post_media_asset import platform_post_media_asset
from app.models.youtube_metadata import YouTubeMetadata, YouTubeContentType
from app.utils.supabase_client import get_client
import json
from app.models.social_account import SocialAccount
from app.schemas.schedule_schema import PlatformPostResponse
from sqlalchemy.future import select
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


BUCKET_NAME = "media"
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/x-matroska"}

# Upload file lên Supabase và trả metadata
async def upload_file_to_supabase(file: UploadFile, user_id: str):
    if file.content_type not in ALLOWED_IMAGE_TYPES.union(ALLOWED_VIDEO_TYPES):
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}")

    ext = file.filename.split(".")[-1]
    new_filename = f"{uuid4()}.{ext}"
    storage_path = f"{user_id}/{new_filename}"
    data = await file.read()

    supabase = get_client()
    try:
        supabase.storage.from_(BUCKET_NAME).upload(path=storage_path, file=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")

    public_url = supabase.storage.from_(BUCKET_NAME).get_public_url(storage_path)
    return {
        "storage_path": storage_path,
        "public_url": public_url,
        "file_name": file.filename,
        "file_type": "video" if "video" in file.content_type else "image",
    }

@router.post("/schedule-post")
async def schedule_post(
    prompt: str = Form(...),
    platform: str = Form(...),
    preview_content: str = Form(...),
    social_account_id: str = Form(..., description="ID tài khoản mạng xã hội dùng để đăng bài"),
    scheduled_at: str = Form(...),
    media_files: Optional[List[UploadFile]] = File(None),
    platform_specific_data: Optional[str] = Form(None),
    brand_name: Optional[str] = Form(None),
    posting_purpose: Optional[str] = Form(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        try:
            scheduled_at = datetime.fromisoformat(scheduled_at.strip().replace("Z", "+00:00"))
            scheduled_at = scheduled_at.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        except Exception as dt_err:
            raise HTTPException(status_code=400, detail=f"scheduled_at không hợp lệ: {dt_err}")

        parsed_data = None
        if platform_specific_data:
            try:
                parsed_data = json.loads(platform_specific_data)
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail="platform_specific_data không phải là chuỗi JSON hợp lệ")

        asset = None
        if media_files:
            if platform.lower() == "youtube":
                if len(media_files) != 1:
                    raise HTTPException(status_code=400, detail="YouTube chỉ cho phép đăng một video duy nhất")
                if media_files[0].content_type not in ALLOWED_VIDEO_TYPES:
                    raise HTTPException(status_code=400, detail="YouTube yêu cầu file upload phải là video")

            uploaded_urls = []
            storage_paths = []
            file_names = []
            file_type = "image"

            for file in media_files:
                meta = await upload_file_to_supabase(file, current_user.id)
                uploaded_urls.append(meta["public_url"])
                storage_paths.append(meta["storage_path"])
                file_names.append(meta["file_name"])
                if "video" in meta["file_type"]:
                    file_type = "video"

            asset = MediaAsset(
                user_id=current_user.id,
                storage_path=", ".join(storage_paths),
                file_name=", ".join(file_names),
                file_type=file_type,
                url=uploaded_urls,
                uploaded_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
                prompt_for_content=prompt,
                brand_name=brand_name,
                posting_purpose=posting_purpose
            )
            db.add(asset)
            await db.flush()
        elif platform.lower() == "youtube":
            raise HTTPException(status_code=400, detail="YouTube yêu cầu phải có đúng một video để đăng bài")

        platform_post = PlatformPost(
            social_account_id=social_account_id,
            platform=platform,
            platform_specific_data=parsed_data,
            scheduled_at=scheduled_at,
            generated_content=preview_content if platform.lower() != "youtube" else None,
            status="ready"
        )
        db.add(platform_post)
        await db.flush()

        if asset:
            await db.execute(
                platform_post_media_asset.insert().values(
                    platform_post_id=platform_post.id,
                    media_asset_id=asset.id
                )
            )

        if platform.lower() == "youtube":
            try:
                generated_metadata = await OpenAIService.generate_content(
                    prompt=prompt,
                    platform=platform,
                    platform_specific_data=parsed_data,
                    brand_name=brand_name,
                    posting_purpose=posting_purpose,
                    custom_system_prompt=current_user.custom_system_prompt
                )

                if not isinstance(generated_metadata, dict):
                    generated_metadata = {
                        "title": "Untitled",
                        "description": preview_content,
                        "tags": [],
                        "privacy_status": "public",
                        "content_type": "regular",
                        "shorts_hashtags": []
                    }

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


@router.get("/platform-posts", response_model=List[PlatformPostResponse])
async def get_platform_posts_by_user(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
    skip: int = 0,
    limit: int = 100
):
    """
    Lấy danh sách platform_post theo user hiện tại.
    """
    try:
        # Lấy tất cả social_account_id của user
        result = await db.execute(
            select(SocialAccount.id).where(SocialAccount.user_id == current_user.id)
        )
        social_account_ids = [row[0] for row in result.all()]
        if not social_account_ids:
            return []
        # Lấy các platform_post liên quan
        result = await db.execute(
            select(PlatformPost).where(PlatformPost.social_account_id.in_(social_account_ids)).order_by(PlatformPost.created_at.desc()).offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        # Map sang response schema, thêm post_id = id
        response = [
            PlatformPostResponse(
                id=post.id,
                post_id=post.id,  # map id sang post_id cho schema
                social_account_id=post.social_account_id,
                platform=post.platform,
                status=post.status,
                scheduled_at=post.scheduled_at,
                generated_content=post.generated_content,
                post_url=post.post_url,
                created_at=post.created_at,
                updated_at=post.updated_at
            ) for post in posts
        ]
        return response
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi lấy danh sách platform_post: {e}")

@router.get("/platform-posts/published", response_model=List[PlatformPostResponse])
async def get_published_platform_posts_by_user(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
    skip: int = 0,
    limit: int = 100
):
    """
    Lấy danh sách platform_post đã đăng (status='published') theo user hiện tại.
    """
    try:
        result = await db.execute(
            select(SocialAccount.id).where(SocialAccount.user_id == current_user.id)
        )
        social_account_ids = [row[0] for row in result.all()]
        if not social_account_ids:
            return []
        result = await db.execute(
            select(PlatformPost).where(
                PlatformPost.social_account_id.in_(social_account_ids),
                PlatformPost.status == 'published'
            ).order_by(PlatformPost.created_at.desc()).offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        response = [
            PlatformPostResponse(
                id=post.id,
                post_id=post.id,
                social_account_id=post.social_account_id,
                platform=post.platform,
                status=post.status,
                scheduled_at=post.scheduled_at,
                generated_content=post.generated_content,
                post_url=post.post_url,
                created_at=post.created_at,
                updated_at=post.updated_at
            ) for post in posts
        ]
        return response
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi lấy danh sách platform_post đã đăng: {e}")

@router.get("/platform-posts/unpublished", response_model=List[PlatformPostResponse])
async def get_unpublished_platform_posts_by_user(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
    skip: int = 0,
    limit: int = 100
):
    """
    Lấy danh sách platform_post chưa đăng (status khác 'published') theo user hiện tại.
    """
    try:
        result = await db.execute(
            select(SocialAccount.id).where(SocialAccount.user_id == current_user.id)
        )
        social_account_ids = [row[0] for row in result.all()]
        if not social_account_ids:
            return []
        result = await db.execute(
            select(PlatformPost).where(
                PlatformPost.social_account_id.in_(social_account_ids),
                PlatformPost.status != 'published'
            ).order_by(PlatformPost.created_at.desc()).offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        response = [
            PlatformPostResponse(
                id=post.id,
                post_id=post.id,
                social_account_id=post.social_account_id,
                platform=post.platform,
                status=post.status,
                scheduled_at=post.scheduled_at,
                generated_content=post.generated_content,
                post_url=post.post_url,
                created_at=post.created_at,
                updated_at=post.updated_at
            ) for post in posts
        ]
        return response
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi lấy danh sách platform_post chưa đăng: {e}")




# @router.post("/schedule", status_code=status.HTTP_201_CREATED)
# async def schedule_post(
#     body: dict = Body(...),
#     db: AsyncSession = Depends(get_db),
#     current_user = Depends(get_current_user)
# ):
#     """
#     Đặt lịch đăng bài lên nền tảng.
#     Body: {
#         "media_asset_id": str,
#         "social_account_id": str,
#         "platform": str,
#         "scheduled_at": str (ISO format),
#         "platform_specific_data": dict
#     }
#     """
#     try:
#         scheduled_at = datetime.fromisoformat(body["scheduled_at"])
#         platform_post = await schedule_platform_post(
#             db=db,
#             media_asset_id=body["media_asset_id"],
#             social_account_id=body["social_account_id"],
#             platform=body["platform"],
#             scheduled_at=scheduled_at,
#             platform_specific_data=body.get("platform_specific_data", {}),
#             current_user_id=current_user.id
#         )
#         return {
#             "platform_post_id": str(platform_post.id),
#             "status": platform_post.status,
#             "scheduled_at": platform_post.scheduled_at,
#             "message": "Đã tạo lịch đăng bài thành công"
#         }
#     except ValueError as e:
#         raise HTTPException(status_code=400, detail=str(e))
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"Internal error: {e}")
