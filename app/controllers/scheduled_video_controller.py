from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.ext.asyncio import AsyncSession
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.services.Service_Impl.scheduled_video_service import schedule_platform_post
from datetime import datetime

router = APIRouter()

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
