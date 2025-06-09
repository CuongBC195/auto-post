from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession # Added import
import uuid
import httpx
from typing import List
from fastapi import Query
from app.database.database import get_db
from app.dto.social_account_dto import SocialAccountResponse
from app.dto.facebook_dto import FacebookTokenRequest
from app.services.Service_Impl.facebook_acc_service import FacebookService
from app.middlewares.auth_middleware import get_current_user


router = APIRouter()


@router.post("/facebook", response_model=SocialAccountResponse, status_code=status.HTTP_201_CREATED)
async def add_facebook_account(
    data: FacebookTokenRequest,
    db: AsyncSession = Depends(get_db), # Changed Session to AsyncSession
    current_user = Depends(get_current_user)
):
    """
    Thêm tài khoản Facebook Page vào hệ thống.
    
    - **access_token**: Facebook Page Access Token
    - **page_id**: ID của Facebook Page
    """
    try:
        social_account_orm = await FacebookService.add_facebook_account(
            db=db, 
            user_id=current_user.id, 
            data=data
        )
        # Explicitly serialize to Pydantic model
        response_data = SocialAccountResponse.from_orm(social_account_orm)
        return response_data
    except HTTPException as e:
        raise e
    except Exception as e:
        # Added detailed logging for unhandled exceptions
        print(f"Unhandled exception in add_facebook_account: {type(e).__name__} - {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi xử lý yêu cầu: {str(e)}"
        )


@router.get("/accounts", response_model=List[SocialAccountResponse])
async def get_social_accounts(
    db: AsyncSession = Depends(get_db), # Changed Session to AsyncSession
    current_user = Depends(get_current_user)
):
    """
    Lấy danh sách tài khoản mạng xã hội của người dùng hiện tại.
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


@router.get("/{account_id}", response_model=SocialAccountResponse)
async def get_social_account(
    account_id: uuid.UUID,
    db: AsyncSession = Depends(get_db), # Changed Session to AsyncSession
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
    db: AsyncSession = Depends(get_db), # Changed Session to AsyncSession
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
@router.get("/auth/facebook/callback")
async def facebook_callback(code: str = Query(...), state: str = Query(None)):
    """
    Facebook OAuth callback nhận 'code' và đổi lấy access token.
    """
    app_id = "1047016436938760"
    app_secret = "YOUR_APP_SECRET"
    redirect_uri = "http://127.0.0.1:8000/api/v1/auth/facebook/callback"

    token_url = "https://graph.facebook.com/v23.0/oauth/access_token"
    params = {
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "client_secret": app_secret,
        "code": code
    }

    async with httpx.AsyncClient() as client:
        resp = await client.get(token_url, params=params)
    
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)
    
    data = resp.json()
    access_token = data.get("access_token")

    # TODO: Lưu access_token vào database hoặc xử lý tiếp

    return {"access_token": access_token, "message": "Token lấy thành công"}