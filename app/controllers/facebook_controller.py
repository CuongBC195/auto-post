from fastapi import APIRouter, Depends, HTTPException, status, Query, Body, Path
import httpx
import uuid
import httpx
from typing import List
from app.database.database import get_db
from app.dto.facebook_dto import FacebookTokenRequest, FacebookResponse
from app.services.Service_Impl.facebook_acc_service import FacebookService
from app.middlewares.auth_middleware import get_current_user
from sqlalchemy.ext.asyncio import AsyncSession
router = APIRouter()
import traceback

# Lưu tạm thông tin đăng nhập Facebook qua state
facebook_oauth_temp_store = {}

# @router.post("/prepare-facebook-login")
# async def prepare_facebook_login(
#     app_id: str = Query(...),
#     app_secret: str = Query(...)
# ):
#     """
#     API để lưu tạm thông tin app_id và app_secret trước khi bắt đầu Facebook login.
#     Trả về state UUID cho frontend dùng để redirect đến Facebook.
#     """
#     state = str(uuid.uuid4())
#     facebook_oauth_temp_store[state] = {
#         "app_id": app_id,
#         "app_secret": app_secret
#     }
#     return {"state": state}

@router.get("/auth/facebook/init")
async def initiate_facebook_auth():
    """
    Khởi tạo Facebook OAuth flow.
    Trả về URL để frontend redirect hoặc mở popup.
    """
    app_id = "3963514487236563"
    redirect_uri = "https://2d49-171-224-181-76.ngrok-free.app/api/v1/facebook/auth/facebook/callback"
    scope = "read_insights,pages_show_list,business_management,pages_read_engagement,pages_manage_metadata,pages_read_user_content,pages_manage_posts,pages_manage_engagement,business_management,instagram_basic,instagram_content_publish,instagram_manage_insights"
    
    # Tạo state ngẫu nhiên
    import secrets
    state = secrets.token_urlsafe(32)
    
    facebook_auth_url = f"https://www.facebook.com/v23.0/dialog/oauth?client_id={app_id}&redirect_uri={redirect_uri}&scope={scope}&state={state}"
    
    return {
        "auth_url": facebook_auth_url,
        "state": state
    }

@router.get("/auth/facebook/callback")
async def facebook_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: AsyncSession = Depends(get_db)
):
    """
    Facebook OAuth callback

    Args:
        code (str): Mã Facebook trả về sau khi user chấp nhận quyền. Dùng để đổi lấy user access token.
        state (str): Chuỗi ngẫu nhiên để chống CSRF; cần khớp với state đã gửi đi (nếu dùng prepare-facebook-login).

    Flow:
        1. Gửi request này kèm `code`, backend gọi Facebook để lấy `user_access_token`.
        2. Trả về `user_access_token` cho frontend.
        3. Frontend gọi POST /save-accounts cùng `user_access_token` để lưu vào DB.
    """
    # if state not in facebook_oauth_temp_store:
    #     raise HTTPException(
    #         status_code=status.HTTP_400_BAD_REQUEST,
    #         detail="State không hợp lệ hoặc đã hết hạn."
    #     )

    # app_data = facebook_oauth_temp_store.pop(state)
    app_id = "3963514487236563"
    app_secret = "f1a23f26f42ea49cb35d996b0177adac"
    redirect_uri = "https://2d49-171-224-181-76.ngrok-free.app/api/v1/facebook/auth/facebook/callback"
    # lt --port 8000 --host https://loca.lt
# uvicorn main:app --host 0.0.0.0 --port 8443 `
# >> --ssl-certfile="C:\Users\Admin\dangbai.doiquanai.vn.crt" `
# >> --ssl-keyfile="C:\Users\Admin\dangbai.doiquanai.vn.key"
    token_url = "https://graph.facebook.com/v23.0/oauth/access_token"
    params_user_token = {
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "client_secret": app_secret,
        "code": code 
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(token_url, params=params_user_token)
            resp.raise_for_status()
            data = resp.json()
            user_access_token = data.get("access_token")

            if not user_access_token:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Không lấy được user access token từ Facebook."
                )

        return {
            "message": "User access token fetched successfully from Facebook.",
            "user_access_token": user_access_token,
            "state": state
        }

    except httpx.HTTPStatusError as e:
        try:
            fb_error = e.response.json().get("error", {})
            msg = fb_error.get("message", e.response.text)
            raise HTTPException(status_code=e.response.status_code, detail=msg)
        except Exception:
            raise HTTPException(status_code=e.response.status_code, detail=e.response.text)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi không xác định: {str(e)}"
        )

@router.post("/facebook", response_model=FacebookResponse, status_code=status.HTTP_201_CREATED)
async def add_facebook_account(
    data: FacebookTokenRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Thêm tài khoản mạng xã hội (Facebook/Instagram).

    Body (FacebookTokenRequest):
        user_access_token (str): Token lấy được từ Facebook callback.
        platform (str): "facebook" hoặc "instagram" – xác định loại tài khoản.

    Trả về: FacebookResponse – thông tin tài khoản đã lưu.
    """
    try:
        social_account_orm = await FacebookService.add_facebook_account(
            db=db, 
            user_id=current_user.id, 
            data=data
        )
        response_data = FacebookResponse.from_orm(social_account_orm)
        return response_data
    except HTTPException as e:
        raise e
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi xử lý yêu cầu: {str(e)}"
        )

@router.get("/accounts", response_model=List[FacebookResponse])
async def get_social_accounts(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lấy danh sách tài khoản mạng xã hội của user hiện tại.

    Returns: List[FacebookResponse]
    """
    try:
        accounts = await FacebookService.get_user_social_accounts(
            db=db, 
            user_id=current_user.id
        )
        return accounts
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi lấy danh sách tài khoản: {str(e)}"
        )

@router.get("/{account_id}", response_model=FacebookResponse)
async def get_social_account(
    account_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lấy chi tiết một tài khoản mạng xã hội.

    Args:
        account_id (UUID): ID của social_account.

    Returns: FacebookResponse
    """
    account = await FacebookService.get_social_account(
        db=db, 
        account_id=account_id, 
        user_id=current_user.id
    )
    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài khoản mạng xã hội"
        )
    return account

@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_account(
    account_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Xóa tài khoản mạng xã hội theo ID.

    Args:
        account_id (UUID): ID của social_account cần xoá.
    """
    deleted = await FacebookService.delete_social_account(
        db=db,
        account_id=account_id,
        user_id=current_user.id
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Không tìm thấy tài khoản mạng xã hội"
        )
    return None

@router.post("/publish", status_code=200)
async def publish_platform_post(
    platform_post_id: uuid.UUID = Body(..., embed=True, description="ID của bản ghi platform_posts muốn đăng"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Đăng bài lên nền tảng dựa trên bản ghi `platform_posts`.

    Body:
        platform_post_id (UUID): ID của bản ghi muốn đăng. Backend xác định nền tảng & token liên quan.

    Notes:
        • Kiểm tra quyền sở hữu: user hiện tại phải sở hữu platform_post.
        • Sau khi đăng thành công, cập nhật `status` và `post_url` trong platform_posts.
    """
    try:
        from app.models.platform_post import PlatformPost
        from app.models.post import Post
        # Lấy platform_post và kiểm tra quyền
        platform_post = await db.get(PlatformPost, platform_post_id)
        if not platform_post:
            raise HTTPException(status_code=404, detail="Không tìm thấy bản ghi platform_post.")
        post = await db.get(Post, platform_post.post_id)
        if not post or post.user_id != current_user.id:
            raise HTTPException(status_code=403, detail="Bạn không có quyền đăng bài này.")
        # Gọi service đăng bài
        result = await FacebookService.publish_platform_post(
            db=db,
            platform_post_id=platform_post_id
        )
        return {"success": True, "data": result}
    except HTTPException as e:
        raise e
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Lỗi khi đăng bài lên nền tảng: {str(e)}")

@router.get("/accounts/facebook", response_model=List[FacebookResponse])
async def get_facebook_accounts(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lấy danh sách tài khoản Facebook của user hiện tại.
    """
    try:
        accounts = await FacebookService.get_user_social_accounts(
            db=db, 
            user_id=current_user.id
        )
        facebook_accounts = [acc for acc in accounts if acc.platform == "facebook"]
        return facebook_accounts
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi lấy danh sách tài khoản Facebook: {str(e)}"
        )

@router.get("/accounts/instagram", response_model=List[FacebookResponse])
async def get_instagram_accounts(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lấy danh sách tài khoản Instagram của user hiện tại.
    """
    try:
        accounts = await FacebookService.get_user_social_accounts(
            db=db, 
            user_id=current_user.id
        )
        instagram_accounts = [acc for acc in accounts if acc.platform == "instagram"]
        return instagram_accounts
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi lấy danh sách tài khoản Instagram: {str(e)}"
        )

@router.post("/save-accounts", response_model=List[FacebookResponse], status_code=status.HTTP_201_CREATED)
async def save_all_social_accounts(
    user_access_token: str = Body(..., embed=True, description="User access token từ Facebook callback"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lưu tất cả Facebook Pages và Instagram Business Accounts liên kết.
    
    Body:
        user_access_token (str): Token lấy được từ Facebook callback.
    
    Trả về: Danh sách các tài khoản đã lưu (Facebook Pages + Instagram accounts).
    """
    try:
        from app.dto.facebook_dto import FacebookTokenRequest
        token_request = FacebookTokenRequest(
            user_access_token=user_access_token,
            platform="facebook"  # Mặc định là facebook
        )
        
        # Gọi service để lưu tất cả Pages và Instagram accounts
        saved_accounts = await FacebookService.add_all_facebook_pages(
            db=db, 
            user_id=current_user.id, 
            data=token_request
        )
        
        from app.dto.facebook_dto import FacebookResponse
        response_data = [FacebookResponse.from_orm(account) for account in saved_accounts]

        return response_data
    except HTTPException as e:
        raise e
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi lưu tài khoản: {str(e)}"
        )


