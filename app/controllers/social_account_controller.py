from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
import uuid
from typing import List

from app.database.database import get_db
from app.dto.social_account_dto import FacebookTokenRequest, SocialAccountResponse
from app.services.social_account_service import SocialAccountService
from app.middlewares.auth_middleware import get_current_user


router = APIRouter()


@router.post("/facebook", response_model=SocialAccountResponse, status_code=status.HTTP_201_CREATED)
async def add_facebook_account(
    data: FacebookTokenRequest,
    db: Session = Depends(get_db),
    current_user = Depends(get_current_user)
):
    """
    Thêm tài khoản Facebook Page vào hệ thống.
    
    - **access_token**: Facebook Page Access Token
    - **page_id**: ID của Facebook Page
    """
    try:
        social_account = await SocialAccountService.add_facebook_account(
            db=db, 
            user_id=current_user.id, 
            data=data
        )
        return social_account
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Đã xảy ra lỗi khi xử lý yêu cầu: {str(e)}"
        )


@router.get("", response_model=List[SocialAccountResponse])
async def get_social_accounts(
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
    db: Session = Depends(get_db),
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
