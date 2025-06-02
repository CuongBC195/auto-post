import uuid
import requests
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any

from app.models.social_account import SocialAccount
from app.utils.crypto import token_encryption
from app.dto.social_account_dto import FacebookTokenRequest
from app.exceptions.api_exceptions import BadRequestException, UnauthorizedException


class SocialAccountService:
    """
    Service xử lý các thao tác liên quan đến tài khoản mạng xã hội.
    """
    
    @staticmethod
    async def add_facebook_account(
        db: Session, 
        user_id: uuid.UUID, 
        data: FacebookTokenRequest
    ) -> SocialAccount:
        """
        Thêm tài khoản Facebook Page vào hệ thống.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            data: Dữ liệu token Facebook
            
        Returns:
            Đối tượng SocialAccount đã được tạo
            
        Raises:
            BadRequestException: Nếu token không hợp lệ
            UnauthorizedException: Nếu không có quyền truy cập
        """
        # Xác thực token bằng cách gọi API Facebook
        page_info = SocialAccountService._verify_facebook_token(data.access_token, data.page_id)
        
        # Kiểm tra xem đã có tài khoản nào với platform và account_id này chưa
        existing_account = db.query(SocialAccount).filter(
            SocialAccount.user_id == user_id,
            SocialAccount.platform == "facebook",
            SocialAccount.account_id == data.page_id
        ).first()
        
        # Mã hóa token trước khi lưu
        encrypted_token = token_encryption.encrypt(data.access_token)
        
        if existing_account:
            # Cập nhật token nếu tài khoản đã tồn tại
            existing_account.access_token = encrypted_token
            existing_account.account_name = page_info["name"]
            existing_account.is_active = True
            existing_account.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing_account)
            return existing_account
        else:
            # Tạo mới tài khoản nếu chưa tồn tại
            social_account = SocialAccount(
                user_id=user_id,
                platform="facebook",
                account_name=page_info["name"],
                account_id=data.page_id,
                access_token=encrypted_token,
                is_active=True
            )
            
            db.add(social_account)
            db.commit()
            db.refresh(social_account)
            return social_account
    
    @staticmethod
    def _verify_facebook_token(access_token: str, page_id: str) -> Dict[str, Any]:
        """
        Xác thực Facebook Page Access Token bằng cách gọi API Facebook.
        
        Args:
            access_token: Facebook Page Access Token
            page_id: ID của Facebook Page
            
        Returns:
            Thông tin của Facebook Page
            
        Raises:
            BadRequestException: Nếu token không hợp lệ
            UnauthorizedException: Nếu không có quyền truy cập
        """
        try:
            # Gọi API Facebook để lấy thông tin Page
            url = f"https://graph.facebook.com/v17.0/{page_id}"
            params = {
                "fields": "name,id",
                "access_token": access_token
            }
            
            response = requests.get(url, params=params)
            data = response.json()
            
            # Kiểm tra lỗi từ Facebook API
            if "error" in data:
                error_message = data["error"].get("message", "Invalid Facebook token")
                error_code = data["error"].get("code", 400)
                
                if error_code in [190, 102, 104]:
                    # Mã lỗi liên quan đến token không hợp lệ hoặc hết hạn
                    raise UnauthorizedException(error_message)
                else:
                    raise BadRequestException(error_message)
            
            return data
        except requests.RequestException as e:
            raise BadRequestException(f"Không thể kết nối đến Facebook API: {str(e)}")
    
    @staticmethod
    async def get_user_social_accounts(db: Session, user_id: uuid.UUID) -> list[SocialAccount]:
        """
        Lấy danh sách tài khoản mạng xã hội của người dùng.
        
        Args:
            db: Database session
            user_id: ID của người dùng
            
        Returns:
            Danh sách các tài khoản mạng xã hội
        """
        accounts = db.query(SocialAccount).filter(
            SocialAccount.user_id == user_id
        ).all()
        
        return accounts
    
    @staticmethod
    async def get_social_account(db: Session, account_id: uuid.UUID, user_id: uuid.UUID) -> Optional[SocialAccount]:
        """
        Lấy thông tin một tài khoản mạng xã hội cụ thể.
        
        Args:
            db: Database session
            account_id: ID của tài khoản mạng xã hội
            user_id: ID của người dùng
            
        Returns:
            Đối tượng SocialAccount hoặc None nếu không tìm thấy
        """
        account = db.query(SocialAccount).filter(
            SocialAccount.id == account_id,
            SocialAccount.user_id == user_id
        ).first()
        
        return account
    
    @staticmethod
    async def delete_social_account(db: Session, account_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Xóa một tài khoản mạng xã hội.
        
        Args:
            db: Database session
            account_id: ID của tài khoản mạng xã hội
            user_id: ID của người dùng
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        account = await SocialAccountService.get_social_account(db, account_id, user_id)
        
        if not account:
            return False
        
        db.delete(account)
        db.commit()
        
        return True
