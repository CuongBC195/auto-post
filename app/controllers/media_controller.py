from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, status, Body
from typing import List, Optional
from uuid import uuid4
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.models.media_asset import MediaAsset
from app.utils.supabase_client import get_client
from typing import Annotated
router = APIRouter()

BUCKET_NAME = "media"
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/x-matroska"}

# merged single-image upload into /upload/images endpoint
async def _process_single_image(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Internal helper to save one image and return (id, url). Not exposed as route."""
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported image type")

    # Tạo tên file lưu trữ duy nhất và đường dẫn lưu vào bucket
    ext = file.filename.split(".")[-1]
    new_filename = f"{uuid4()}.{ext}"
    storage_path = f"{current_user.id}/{new_filename}"

    # Đọc dữ liệu file dạng bytes
    data = await file.read()

    supabase = get_client()
    try:
        # Upload file lên Supabase Storage
        supabase.storage.from_(BUCKET_NAME).upload(
            path=storage_path,
            file=data
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")

    # Lấy URL công khai của file
    public_url = supabase.storage.from_(BUCKET_NAME).get_public_url(storage_path)
    return {
        "storage_path": storage_path,
        "public_url": public_url,
        "file_name": file.filename,
        "file_type": file.content_type,
    }

# ----------------- Upload Images (single / multiple) -----------------
# Accept both single and multiple files via same endpoint
@router.post("/upload/images", status_code=status.HTTP_201_CREATED)
async def upload_images(
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Upload one or many images, return list of asset ids & urls"""
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    # allow caller to send a single file as non-list using Swagger; ensure iterable
    if isinstance(files, UploadFile):
        files = [files]

    urls = []
    first_meta = None
    for file in files:
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported image type: {file.content_type}")

        meta = await _process_single_image(file, db, current_user)
        urls.append(meta["public_url"])
        if first_meta is None:
            first_meta = meta

    now = datetime.utcnow()
    # Insert single asset record
    asset = MediaAsset(
        user_id=current_user.id,
        storage_path=first_meta["storage_path"],
        file_name=first_meta["file_name"],
        file_type="image",
        url=urls,
        uploaded_at=now,
        updated_at=now,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)

    return {
        "id": str(asset.id),
        "urls": urls,
        "message": "Upload thành công. Vui lòng nhập prompt cho asset này.",
        "require_prompt": True
    }

# ----------------- Upload Video -----------------
@router.post("/upload/video", status_code=status.HTTP_201_CREATED)
async def upload_video(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """Upload a single video file"""
    if file.content_type not in ALLOWED_VIDEO_TYPES:
        raise HTTPException(status_code=400, detail="Unsupported video type")

    ext = file.filename.split(".")[-1]
    new_filename = f"{uuid4()}.{ext}"
    storage_path = f"{current_user.id}/{new_filename}"

    data = await file.read()
    supabase = get_client()
    try:
        supabase.storage.from_(BUCKET_NAME).upload(path=storage_path, file=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upload failed: {e}")

    public_url = supabase.storage.from_(BUCKET_NAME).get_public_url(storage_path)
    now = datetime.utcnow()

    asset = MediaAsset(
        user_id=current_user.id,
        storage_path=storage_path,
        file_name=file.filename,
        file_type="video",
        url=[public_url],
        uploaded_at=now,
        updated_at=now,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)

    return {
        "id": str(asset.id),
        "url": public_url,
        "message": "Upload thành công. Vui lòng nhập prompt cho asset này.",
        "require_prompt": True
    }

@router.post("/media/prompt", status_code=status.HTTP_200_OK)
async def set_prompt_for_media(
    body: Annotated[dict, Body(...)],
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    asset_id = body["asset_id"]
    prompt = body["prompt"]
    print(asset_id, prompt)
    """Cập nhật prompt_for_content cho một media asset đã upload."""
    asset = await db.get(MediaAsset, asset_id)
    if not asset or asset.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Asset not found or not owned by user")
    asset.prompt_for_content = prompt
    asset.updated_at = datetime.utcnow()
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return {"id": str(asset.id), "prompt_for_content": asset.prompt_for_content, "message": "Prompt đã được cập nhật."}

class BrandNameUpdate(BaseModel):
    brand_name: Optional[str] = None

class PostingPurposeUpdate(BaseModel):
    posting_purpose: Optional[str] = None

@router.get("/media/{asset_id}/brand_name", status_code=200)
async def get_brand_name(asset_id: str, db: AsyncSession = Depends(get_db), current_user = Depends(get_current_user)):
    asset = await db.get(MediaAsset, asset_id)
    if not asset or asset.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Asset not found or not owned by user")
    return {"brand_name": asset.brand_name}

@router.put("/media/{asset_id}/brand_name", status_code=200)
async def update_brand_name(asset_id: str, data: BrandNameUpdate, db: AsyncSession = Depends(get_db), current_user = Depends(get_current_user)):
    asset = await db.get(MediaAsset, asset_id)
    if not asset or asset.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Asset not found or not owned by user")
    asset.brand_name = data.brand_name
    asset.updated_at = datetime.utcnow()
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return {"brand_name": asset.brand_name, "message": "Brand name đã được cập nhật."}

@router.get("/media/{asset_id}/posting_purpose", status_code=200)
async def get_posting_purpose(asset_id: str, db: AsyncSession = Depends(get_db), current_user = Depends(get_current_user)):
    asset = await db.get(MediaAsset, asset_id)
    if not asset or asset.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Asset not found or not owned by user")
    return {"posting_purpose": asset.posting_purpose}

@router.put("/media/{asset_id}/posting_purpose", status_code=200)
async def update_posting_purpose(asset_id: str, data: PostingPurposeUpdate, db: AsyncSession = Depends(get_db), current_user = Depends(get_current_user)):
    asset = await db.get(MediaAsset, asset_id)
    if not asset or asset.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Asset not found or not owned by user")
    asset.posting_purpose = data.posting_purpose
    asset.updated_at = datetime.utcnow()
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return {"posting_purpose": asset.posting_purpose, "message": "Posting purpose đã được cập nhật."}
