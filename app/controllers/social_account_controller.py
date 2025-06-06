from fastapi import APIRouter, Depends, HTTPException, Query, status
import httpx
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession # Added import
import uuid
from ..models.social_account import SocialAccount # FIXME: Giả định tên model SocialAccount và vị trí file
from ..models.user import User # FIXME: Giả định model User cho current_user và vị trí file
from ..services.social_account_service import SocialAccountService # FIXME: Kiểm tra đường dẫn import
from ..dto.social_account_dto import FacebookTokenRequest # FIXME: Kiểm tra đường dẫn import và tên DTO
from app.exceptions.base_exception import BadRequestException, UnauthorizedException # FIXME: Kiểm tra đường dẫn import cho exceptions
from typing import List
from fastapi import Query
from app.database.database import get_db
from app.dto.social_account_dto import FacebookTokenRequest, SocialAccountResponse
from app.services.social_account_service import SocialAccountService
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
        social_account_orm = await SocialAccountService.add_facebook_account(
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
        accounts = await SocialAccountService.get_user_social_accounts(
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
    account = await SocialAccountService.get_social_account(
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
    deleted = await SocialAccountService.delete_social_account(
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
async def facebook_callback(
    code: str = Query(...),
    state: str = Query(None), # State vẫn được nhận, có thể dùng để client xác minh sau này
    # db: AsyncSession = Depends(get_db) # Không cần db session nếu chỉ lấy token
):
    """
    Facebook OAuth callback:
    1. Nhận 'code' và đổi lấy user_access_token.
    2. Trả về user_access_token cho client.
    Client sẽ sử dụng token này để gọi một API khác (đã được xác thực JWT)
    để thực sự xử lý và lưu tài khoản Facebook.
    """
    app_id = "1064251148937182" # FIXME: Nên lấy từ settings/env variables
    app_secret = "c2e332b55b5519e86b2cfb6d8a15e8c2" # FIXME: Nên lấy từ settings/env variables
    redirect_uri = "https://4f2c-171-224-177-194.ngrok-free.app/api/v1/social-accounts/auth/facebook/callback" # FIXME: Nên lấy từ settings/env variables
    
    token_url = "https://graph.facebook.com/v23.0/oauth/access_token" 

    params_user_token = {
        "client_id": app_id,
        "redirect_uri": redirect_uri,
        "client_secret": app_secret,
        "code": code
    }

    user_access_token = None

    print(f"--- Facebook Callback: Bắt đầu lấy User Access Token ---")
    print(f"URL: {token_url}, Params: {params_user_token}")

    try:
        async with httpx.AsyncClient() as client:
            resp_user_token = await client.get(token_url, params=params_user_token)
            print(f"Facebook User Token Response Status: {resp_user_token.status_code}")
            print(f"Facebook User Token Response Text: {resp_user_token.text}")
            resp_user_token.raise_for_status() 
            
            data_user_token = resp_user_token.json()
            user_access_token = data_user_token.get("access_token")

            if not user_access_token:
                print("Lỗi: Không tìm thấy 'access_token' trong phản hồi từ Facebook.")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Không lấy được user access token từ Facebook."
                )
        
        print(f"User Access Token nhận được thành công: {user_access_token[:20]}...")
        print(f"--- Facebook Callback: Hoàn tất, trả token về cho client --- ")
        return {
            "message": "User access token fetched successfully from Facebook.",
            "user_access_token": user_access_token,
            "state": state # Trả lại state nếu client cần dùng
        }

    except httpx.HTTPStatusError as e_httpx:
        error_detail = f"Lỗi từ Facebook API khi lấy user_access_token: {e_httpx.response.text}"
        try:
            error_json = e_httpx.response.json()
            if "error" in error_json and "message" in error_json["error"]:
                error_detail = f"Lỗi từ Facebook API: {error_json['error']['message']} (Code: {error_json['error'].get('code')}, Type: {error_json['error'].get('type')})"
        except:
            pass 
        
        print(f"!!!!!!!!!! HTTPStatusError KHI LẤY USER ACCESS TOKEN TRONG CALLBACK !!!!!!!!!!!")
        print(f"URL: {e_httpx.request.url}")
        print(f"Status Code: {e_httpx.response.status_code}")
        print(f"Response: {e_httpx.response.text}")
        print(f"!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        raise HTTPException(status_code=e_httpx.response.status_code, detail=error_detail)
    
    except Exception as e_general:
        import traceback
        print(f"!!!!!!!!!! EXCEPTION KHÔNG XÁC ĐỊNH TRONG facebook_callback (khi lấy token) !!!!!!!!!!!")
        print(f"Error type: {type(e_general)}")
        print(f"Error message: {str(e_general)}")
        print(f"Traceback: {traceback.format_exc()}")
        print(f"!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi nội bộ không xác định khi xử lý callback Facebook để lấy token: {str(e_general)}"
        )

    # TODO: Lưu access_token vào database hoặc xử lý tiếp

    return {"access_token": access_token, "message": "Token lấy thành công"}