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
import requests
from app.services.openai_service import AIService
from app.utils.crypto import token_encryption
router = APIRouter()
from app.models.media_asset import MediaAsset
from app.models.platform_post import PlatformPost
from app.models.platform_post_media_asset import platform_post_media_asset
from app.models.youtube_metadata import YouTubeMetadata, YouTubeContentType
from app.utils.supabase_client import get_client
import json
from app.models.social_account import SocialAccount
from app.schemas.schedule_schema import PlatformPostResponse, MediaAssetResponse, YouTubeMetadataResponse
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
import boto3
from boto3.s3.transfer import TransferConfig
from botocore.exceptions import BotoCoreError, ClientError
import io
import os
from botocore.exceptions import BotoCoreError, ClientError
BUCKET_NAME = "media"
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/x-matroska"}
import tempfile
AWS_ACCESS_KEY_ID = "3AQ3SFZ5Z73UYRET37A4"
AWS_SECRET_ACCESS_KEY = "vhnZzeiTjC0F66JBOggCKlazsjlSsvAnObUfLuOV"
AWS_S3_ENDPOINT_URL = "https://s3.hn-1.cloud.cmctelecom.vn"
AWS_REGION_NAME = "us-east-1"  # hoặc "ap-southeast-1", không quan trọng với CMC
BUCKET_NAME = "dangbai"

@router.post("/generate-preview")
async def generate_preview(
    prompt: str = Body(...),
    platform: str = Body(...),
    generate_for: List[str] = Body(...),
    platform_specific_data: Optional[dict] = Body(None),
    brand_name: Optional[str] = Body(None),
    posting_purpose: Optional[str] = Body(None),
    ai_platform: str = Body("openai"),
    current_user=Depends(get_current_user)
):
    try:
        user_prompt = current_user.custom_system_prompt or None

        if ai_platform == "openai":
            if not getattr(current_user, "openai_api_key", None):
                raise HTTPException(400, "Bạn cần nhập OpenAI API key.")
            user_api_key = token_encryption.decrypt(current_user.openai_api_key)
        elif ai_platform == "gemini":
            if not getattr(current_user, "gemini_api_key", None):
                raise HTTPException(400, "Bạn cần nhập Gemini API key.")
            user_api_key = token_encryption.decrypt(current_user.gemini_api_key)
        else:
            raise HTTPException(400, "ai_platform không hợp lệ. Chỉ hỗ trợ: openai, gemini")

        result = {}

        if "short_video" in generate_for:
            short_caption = await AIService.generate_content(
                prompt=prompt,
                platform=platform,
                brand_name=brand_name,
                posting_purpose=posting_purpose,
                platform_specific_data={**(platform_specific_data or {}), "type": "short_video"},
                custom_system_prompt=user_prompt,
                ai_platform=ai_platform,
                api_key=user_api_key
            )
            result["short_video"] = {"caption": short_caption}

        if "long_video" in generate_for:
            long_caption = await AIService.generate_content(
                prompt=prompt,
                platform=platform,
                brand_name=brand_name,
                posting_purpose=posting_purpose,
                platform_specific_data={**(platform_specific_data or {}), "type": "long_video"},
                custom_system_prompt=user_prompt,
                ai_platform=ai_platform,
                api_key=user_api_key
            )
            result["long_video"] = {"caption": long_caption}

        if "youtube" in generate_for:
            youtube_meta = await AIService.generate_content(
                prompt=prompt,
                platform="youtube",  # override tên platform
                brand_name=brand_name,
                posting_purpose=posting_purpose,
                platform_specific_data={**(platform_specific_data or {}), "type": "youtube"},
                custom_system_prompt=user_prompt,
                ai_platform=ai_platform,
                api_key=user_api_key
            )
            result["youtube"] = youtube_meta

        return result

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi sinh nội dung: {e}")



async def upload_file_to_cms(file: UploadFile, user_id: str):
    MAX_VIDEO_SIZE = 5 * 1024 * 1024 * 1024  # 5GB
    if file.content_type not in ALLOWED_IMAGE_TYPES.union(ALLOWED_VIDEO_TYPES):
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {file.content_type}")

    # Đọc dữ liệu file
    raw_data = await file.read()

    # Kiểm tra kích thước file nếu là video
    if file.content_type in ALLOWED_VIDEO_TYPES and len(raw_data) > MAX_VIDEO_SIZE:
        raise HTTPException(status_code=400, detail="Kích thước video vượt quá giới hạn 5GB.")

    ext = file.filename.split(".")[-1]
    new_filename = f"{uuid4()}.{ext}"
    storage_path = f"{user_id}/{new_filename}"

    s3 = boto3.client(
        "s3",
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        region_name=AWS_REGION_NAME,
        endpoint_url=AWS_S3_ENDPOINT_URL
    )

    try:
        # 1. Tạo presigned PUT URL
        presigned_url = s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": BUCKET_NAME,
                "Key": storage_path,
                "ContentType": file.content_type
            },
            ExpiresIn=3600,
            HttpMethod="PUT"
        )

        # 2. Gửi file lên bằng requests (bắt buộc có Content-Length)
        headers = {
            "Content-Type": file.content_type,
            "Content-Length": str(len(raw_data))
        }
        response = requests.put(presigned_url, data=raw_data, headers=headers)

        if not response.ok:
            raise Exception(f"HTTP {response.status_code}: {response.text}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload {storage_path}: {e}")

    public_url = f"{AWS_S3_ENDPOINT_URL}/{BUCKET_NAME}/{storage_path}"

    return {
        "storage_path": storage_path,
        "public_url": public_url,
        "file_name": file.filename,
        "file_type": "video" if "video" in file.content_type else "image",
    }



@router.post("/schedule-post")
async def schedule_post(
    prompt: str = Form(...),
    preview_content: str = Form(...),
    scheduled_at: str = Form(...),
    platform_specific_data: str = Form(...),
    media_files: Optional[List[UploadFile]] = File(None),
    brand_name: Optional[str] = Form(None),
    posting_purpose: Optional[str] = Form(None),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        try:
            data_list = json.loads(platform_specific_data)
        except Exception:
            raise HTTPException(400, "platform_specific_data phải là JSON array.")

        try:
            parsed_preview = json.loads(preview_content)
        except Exception:
            raise HTTPException(400, "preview_content phải là chuỗi JSON hợp lệ.")

        try:
            scheduled_at_dt = datetime.fromisoformat(scheduled_at.strip().replace("Z", "+00:00"))
            scheduled_at_dt = scheduled_at_dt.astimezone(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)
        except Exception as dt_err:
            raise HTTPException(400, f"Lỗi định dạng thời gian: {dt_err}")

        asset = None
        if media_files:
            uploaded_urls, storage_paths, file_names = [], [], []
            file_type = "image"
            for file in media_files:
                meta = await upload_file_to_cms(file, current_user.id)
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

        created_post_ids = []

        for data in data_list:
            platform = data.get("platform")
            social_account_id = data.get("social_account_id")

            if not platform or not social_account_id:
                raise HTTPException(400, "platform hoặc social_account_id thiếu trong platform_specific_data.")

            if platform == "youtube":
                generated_content = None
            elif platform in ["instagram", "facebook", "tiktok"]:
                type_ = data.get("type", "").lower()
                if type_ in ["reels", "shorts"]:
                    generated_content = parsed_preview.get("short_video", {}).get("caption")
                else:
                    generated_content = parsed_preview.get("long_video", {}).get("caption")
            else:
                generated_content = parsed_preview.get("long_video", {}).get("caption")

            platform_post = PlatformPost(
                social_account_id=social_account_id,
                platform=platform,
                scheduled_at=scheduled_at_dt,
                platform_specific_data=data,
                generated_content=generated_content,
                status="ready"
            )
            db.add(platform_post)
            await db.flush()
            created_post_ids.append(platform_post.id)

            if asset:
                await db.execute(
                    platform_post_media_asset.insert().values(
                        platform_post_id=platform_post.id,
                        media_asset_id=asset.id
                    )
                )

            if platform == "youtube":
                youtube_data = parsed_preview.get("youtube", {})
                title = youtube_data.get("title", "Untitled")
                if not title or not str(title).strip():
                    title = "Untitled"
                db.add(YouTubeMetadata(
                    platform_post_id=platform_post.id,
                    title=title,
                    description=youtube_data.get("description", ""),
                    tags=youtube_data.get("tags", []),
                    privacy_status="public",
                    content_type=YouTubeContentType("regular"),
                    shorts_hashtags=[]
                ))

        await db.commit()
        return {"message": "Đã đặt lịch thành công", "post_ids": created_post_ids}

    except Exception as e:
        await db.rollback()
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi đặt lịch: {e}")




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
        result = await db.execute(
            select(SocialAccount.id).where(SocialAccount.user_id == current_user.id)
        )
        social_account_ids = [row[0] for row in result.all()]
        if not social_account_ids:
            return []
        result = await db.execute(
            select(PlatformPost)
            .options(
                selectinload(PlatformPost.media_assets),
                selectinload(PlatformPost.youtube_metadata)
            )
            .where(PlatformPost.social_account_id.in_(social_account_ids))
            .order_by(PlatformPost.created_at.desc())
            .offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        response = []
        for post in posts:
            media_assets = [MediaAssetResponse.from_orm(asset) for asset in post.media_assets]
            youtube_metadata = None
            if post.platform == "youtube" and post.youtube_metadata:
                youtube_metadata = YouTubeMetadataResponse.from_orm(post.youtube_metadata)
            response.append(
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
                    updated_at=post.updated_at,
                    media_assets=media_assets,
                    youtube_metadata=youtube_metadata
                )
            )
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
            select(PlatformPost)
            .options(
                selectinload(PlatformPost.media_assets),
                selectinload(PlatformPost.youtube_metadata)
            )
            .where(
                PlatformPost.social_account_id.in_(social_account_ids),
                PlatformPost.status == 'published'
            )
            .order_by(PlatformPost.created_at.desc())
            .offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        response = []
        for post in posts:
            media_assets = [MediaAssetResponse.from_orm(asset) for asset in post.media_assets]
            youtube_metadata = None
            if post.platform == "youtube" and post.youtube_metadata:
                youtube_metadata = YouTubeMetadataResponse.from_orm(post.youtube_metadata)
            response.append(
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
                    updated_at=post.updated_at,
                    media_assets=media_assets,
                    youtube_metadata=youtube_metadata
                )
            )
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
            select(PlatformPost)
            .options(
                selectinload(PlatformPost.media_assets),
                selectinload(PlatformPost.youtube_metadata)
            )
            .where(
                PlatformPost.social_account_id.in_(social_account_ids),
                PlatformPost.status != 'published'
            )
            .order_by(PlatformPost.created_at.desc())
            .offset(skip).limit(limit)
        )
        posts = result.scalars().all()
        response = []
        for post in posts:
            media_assets = [MediaAssetResponse.from_orm(asset) for asset in post.media_assets]
            youtube_metadata = None
            if post.platform == "youtube" and post.youtube_metadata:
                youtube_metadata = YouTubeMetadataResponse.from_orm(post.youtube_metadata)
            response.append(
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
                    updated_at=post.updated_at,
                    media_assets=media_assets,
                    youtube_metadata=youtube_metadata
                )
            )
        return response
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi khi lấy danh sách platform_post chưa đăng: {e}")