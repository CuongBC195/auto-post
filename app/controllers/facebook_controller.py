from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
from uuid import UUID
import httpx
import traceback
import base64
import json
import secrets

from app.database.database import get_db
from app.dto.facebook_dto import FacebookTokenRequest, FacebookResponse
from app.services.facebook_acc_service import FacebookService
from app.middlewares.subscription_middleware import check_active_subscription

from app.configs.settings import settings

router = APIRouter()

# ==========================
#  🔧 Hằng số cấu hình OAuth
# ==========================
FACEBOOK_APP_ID = settings.FACEBOOK_APP_ID
FACEBOOK_APP_SECRET = settings.FACEBOOK_APP_SECRET
REDIRECT_URI = "https://autodangbai.doiquanai.vn/api/v1/facebook/auth/facebook/callback"

FACEBOOK_SCOPE = ",".join([
    "read_insights", "pages_show_list", "business_management",
    "pages_read_engagement", "pages_manage_metadata", "pages_read_user_content",
    "pages_manage_posts", "pages_manage_engagement", "instagram_basic",
    "instagram_content_publish", "instagram_manage_insights"
])


# ==============================
# 1. Khởi tạo liên kết Facebook
# ==============================
@router.get("/auth/facebook/init")
async def initiate_facebook_auth(current_user=Depends(check_active_subscription(required_max_social_accounts=1))):
    """
    Trả về URL để frontend redirect đến Facebook OAuth. Nhúng user_id vào state (base64).
    """
    state_data = {
        "nonce": secrets.token_urlsafe(8),
        "user_id": str(current_user.id)
    }
    state = base64.urlsafe_b64encode(json.dumps(state_data).encode()).decode()

    auth_url = (
        f"https://www.facebook.com/v23.0/dialog/oauth?"
        f"client_id={FACEBOOK_APP_ID}"
        f"&redirect_uri={REDIRECT_URI}"
        f"&scope={FACEBOOK_SCOPE}"
        f"&state={state}"
    )

    return {"auth_url": auth_url, "state": state}
# ==========================
# 2. Xử lý Facebook callback
# ==========================
@router.get("/auth/facebook/callback")
async def facebook_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Callback từ Facebook sau khi người dùng xác nhận quyền.
    - Đổi code => access_token
    - Giải mã state => user_id
    - Gọi service lưu tất cả tài khoản liên kết
    """
    try:
        # 🔓 Giải mã state lấy user_id
        state_json = base64.urlsafe_b64decode(state.encode()).decode()
        state_data = json.loads(state_json)
        user_id = UUID(state_data["user_id"])

        # 🔑 Lấy access_token
        token_url = "https://graph.facebook.com/v23.0/oauth/access_token"
        params = {
            "client_id": FACEBOOK_APP_ID,
            "redirect_uri": REDIRECT_URI,
            "client_secret": FACEBOOK_APP_SECRET,
            "code": code
        }

        async with httpx.AsyncClient() as client:
            response = await client.get(token_url, params=params)
            response.raise_for_status()
            token_data = response.json()
            user_access_token = token_data.get("access_token")

        if not user_access_token:
            raise HTTPException(400, "Không lấy được access token từ Facebook.")

        # 💾 Lưu toàn bộ tài khoản liên kết
        token_request = FacebookTokenRequest(
            user_access_token=user_access_token,
            platform="facebook"
        )
        saved_accounts = await FacebookService.add_all_facebook_pages(
            db=db, user_id=user_id, data=token_request
        )
        return [FacebookResponse.from_orm(acc) for acc in saved_accounts]

    except httpx.HTTPStatusError as e:
        error_msg = e.response.json().get("error", {}).get("message", e.response.text)
        raise HTTPException(e.response.status_code, detail=error_msg)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(500, f"Lỗi xử lý callback: {str(e)}")


# ============================
# 3. Quản lý tài khoản mạng xã hội
# ============================
@router.get("/accounts", response_model=List[FacebookResponse])
async def get_social_accounts(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    accounts = await FacebookService.get_user_social_accounts(db, current_user.id)
    return [FacebookResponse(**acc) for acc in accounts]


@router.get("/accounts/facebook", response_model=List[FacebookResponse])
async def get_facebook_accounts(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    accounts = await FacebookService.get_user_social_accounts(db, current_user.id)
    facebook_accounts = [acc for acc in accounts if acc["platform"] == "facebook"]
    return [FacebookResponse(**acc) for acc in facebook_accounts]


@router.get("/accounts/instagram", response_model=List[FacebookResponse])
async def get_instagram_accounts(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    accounts = await FacebookService.get_user_social_accounts(db, current_user.id)
    instagram_accounts = [acc for acc in accounts if acc["platform"] == "instagram"]
    return [FacebookResponse(**acc) for acc in instagram_accounts]

@router.get("/accounts/youtube", response_model=List[FacebookResponse])
async def get_instagram_accounts(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    accounts = await FacebookService.get_user_social_accounts(db, current_user.id)
    instagram_accounts = [acc for acc in accounts if acc["platform"] == "youtube"]
    return [FacebookResponse(**acc) for acc in instagram_accounts]


@router.get("/{account_id}", response_model=FacebookResponse)
async def get_social_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    account_data = await FacebookService.get_social_account(db, account_id, current_user.id)
    if not account_data:
        raise HTTPException(404, "Không tìm thấy tài khoản mạng xã hội")
    
    # Trả về FacebookResponse với dữ liệu từ service
    return FacebookResponse(
        id=account_data["id"],
        platform=account_data["platform"],
        account_name=account_data["account_name"],
        account_id=account_data["account_id"],
        is_active=account_data["is_active"],
        created_at=account_data["created_at"],
        thumbnail=account_data["thumbnail"]
    )


@router.delete("/{account_id}")
async def delete_social_account(
    account_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(check_active_subscription(required_max_social_accounts=1))
):
    deleted = await FacebookService.delete_social_account(db, account_id, current_user.id)
    if not deleted:
        raise HTTPException(404, "Không tìm thấy tài khoản để xóa")
    return {"message": "Xóa tài khoản thành công"}


# ========================
# 4. Đăng bài lên Facebook
# ========================
# @router.post("/publish", status_code=200)
# async def publish_platform_post(
#     platform_post_id: UUID = Body(..., embed=True),
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(check_active_subscription(required_max_social_accounts=1))
# ):
#     from app.models.platform_post import PlatformPost
#     from app.models.post import Post

#     platform_post = await db.get(PlatformPost, platform_post_id)
#     if not platform_post:
#         raise HTTPException(404, "Không tìm thấy bản ghi platform_post.")

#     post = await db.get(Post, platform_post.post_id)
#     if not post or post.user_id != current_user.id:
#         raise HTTPException(403, "Bạn không có quyền đăng bài này.")

#     result = await FacebookService.publish_platform_post(db=db, platform_post_id=platform_post_id)
#     return {"success": True, "data": result}
