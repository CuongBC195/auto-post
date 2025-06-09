from fastapi import APIRouter, Depends, HTTPException, status, Query, Body
import httpx
import uuid
import httpx
from typing import List
from app.database.database import get_db
from app.dto.social_account_dto import SocialAccountResponse
from app.dto.facebook_dto import FacebookTokenRequest
from app.services.Service_Impl.facebook_acc_service import FacebookService
from app.middlewares.auth_middleware import get_current_user
from sqlalchemy.ext.asyncio import AsyncSession
router = APIRouter()

# Lưu tạm thông tin đăng nhập Facebook qua state
facebook_oauth_temp_store = {}

@router.post("/prepare-facebook-login")
async def prepare_facebook_login(
    app_id: str = Query(...),
    app_secret: str = Query(...)
):
    """
    API để lưu tạm thông tin app_id và app_secret trước khi bắt đầu Facebook login.
    Trả về state UUID cho frontend dùng để redirect đến Facebook.
    """
    state = str(uuid.uuid4())
    facebook_oauth_temp_store[state] = {
        "app_id": app_id,
        "app_secret": app_secret
    }
    return {"state": state}

@router.get("/auth/facebook/callback")
async def facebook_callback(
    code: str = Query(...),
    state: str = Query(...)
):
    """
    Facebook OAuth callback:
    1. Nhận 'code' và 'state'.
    2. Dùng state để tra lại app_id và app_secret từ backend.
    3. Đổi 'code' lấy user_access_token.
    4. Trả về user_access_token cho client.
    """
    if state not in facebook_oauth_temp_store:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="State không hợp lệ hoặc đã hết hạn."
        )

    app_data = facebook_oauth_temp_store.pop(state)
    app_id = app_data["app_id"]
    app_secret = app_data["app_secret"]
    redirect_uri = "https://57e1-171-224-177-194.ngrok-free.app/api/v1/social-accounts/auth/facebook/callback"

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

@router.post("/facebook", response_model=SocialAccountResponse, status_code=status.HTTP_201_CREATED)
async def add_facebook_account(
    data: FacebookTokenRequest,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    try:
        social_account_orm = await FacebookService.add_facebook_account(
            db=db, 
            user_id=current_user.id, 
            data=data
        )
        response_data = SocialAccountResponse.from_orm(social_account_orm)
        return response_data
    except HTTPException as e:
        raise e
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi xử lý yêu cầu: {str(e)}"
        )

@router.get("/accounts", response_model=List[SocialAccountResponse])
async def get_social_accounts(
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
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

@router.get("/{account_id}", response_model=SocialAccountResponse)
async def get_social_account(
    account_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Lấy thông tin một tài khoản mạng xã hội cụ thể.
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
    Xóa một tài khoản mạng xã hội.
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
