import uuid
import requests
import httpx  
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Dict, Any

from app.models.social_account import SocialAccount
from app.utils.crypto import token_encryption
from app.dto.facebook_dto import FacebookTokenRequest
from app.exceptions.api_exceptions import BadRequestException, UnauthorizedException
from app.services.social_account_service import ISocialAccountService

class FacebookService(ISocialAccountService):
    """
    Service xử lý các thao tác liên quan đến tài khoản mạng xã hội Facebook.
    """
    
    @staticmethod
    async def add_facebook_account(
        db: AsyncSession,
        user_id: uuid.UUID,
        data: FacebookTokenRequest  # DTO giờ chỉ còn user_access_token
    ) -> SocialAccount:
        """
        Thêm tài khoản Facebook Page vào hệ thống chỉ sử dụng User Token.
        1. Lấy User ID từ API /me.
        2. Lấy danh sách Page từ API /accounts.
        3. Tự động chọn Page đầu tiên và lưu thông tin.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng (trong hệ thống của chúng ta, không phải Facebook User ID)
            data: Dữ liệu chứa User Access Token
            
        Returns:
            Đối tượng SocialAccount đã được tạo hoặc cập nhật
            
        Raises:
            BadRequestException: Nếu thông tin không hợp lệ, không tìm thấy Page, hoặc token không hợp lệ.
            UnauthorizedException: Nếu token không có quyền truy cập cần thiết.
        """
        fb_user_id_from_token = None
        page_id_to_add = None
        page_name_to_add = None
        page_access_token_to_add = None

        try:
            async with httpx.AsyncClient() as client:
                fb_api_version = "v23.0"  # Hoặc phiên bản API bạn muốn dùng

                # Bước 1: Gọi API /me để lấy Facebook User ID từ User Access Token
                me_url = f"https://graph.facebook.com/{fb_api_version}/me"
                me_params = {"access_token": data.user_access_token, "fields": "id,name"}
                
                print(f"Đang gọi API Facebook: GET {me_url} với token")
                me_response = await client.get(me_url, params=me_params)
                me_response.raise_for_status() # Ném lỗi nếu HTTP status là 4xx hoặc 5xx
                me_data = me_response.json()
                
                fb_user_id_from_token = me_data.get("id")
                user_name_from_token = me_data.get("name") # Có thể dùng để log hoặc kiểm tra

                if not fb_user_id_from_token:
                    raise BadRequestException("Không thể lấy được Facebook User ID từ User Access Token cung cấp. Token có thể không hợp lệ hoặc thiếu quyền truy cập thông tin cơ bản.")
                
                print(f"Lấy thành công Facebook User ID: {fb_user_id_from_token} (Tên: {user_name_from_token}) từ token.")

                # Bước 2: Gọi API /accounts để lấy danh sách Page người dùng quản lý
                accounts_url = f"https://graph.facebook.com/{fb_api_version}/{fb_user_id_from_token}/accounts"
                # Yêu cầu các trường: id (Page ID), name (tên Page), access_token (Page Access Token)
                accounts_params = {"access_token": data.user_access_token, "fields": "id,name,access_token,category,tasks"} 
                
                print(f"Đang gọi API Facebook: GET {accounts_url} với token")
                accounts_response = await client.get(accounts_url, params=accounts_params)
                accounts_response.raise_for_status() # Ném lỗi nếu HTTP status là 4xx hoặc 5xx
                pages_data = accounts_response.json()

                if "data" not in pages_data or not pages_data["data"]:
                    raise BadRequestException(f"Người dùng Facebook (ID: {fb_user_id_from_token}) không quản lý Page nào, hoặc User Token không có quyền 'pages_show_list' cho User này.")

                # Tự động chọn Page đầu tiên từ danh sách
                first_page_info = pages_data["data"][0]
                
                page_id_to_add = first_page_info.get("id") # Đây là Facebook Page ID
                page_name_to_add = first_page_info.get("name")
                page_access_token_to_add = first_page_info.get("access_token") # Đây là Page Access Token

                if not page_id_to_add or not page_name_to_add or not page_access_token_to_add:
                    # Trường hợp này ít khi xảy ra nếu API trả về dữ liệu page hợp lệ
                    raise BadRequestException(f"Không thể lấy đủ thông tin (ID, tên, page access token) từ Page đầu tiên (Facebook Page ID: {page_id_to_add}) được Facebook trả về. Dữ liệu API có thể không đầy đủ.")
                
                print(f"Đã chọn Page đầu tiên: ID={page_id_to_add}, Name='{page_name_to_add}' để thêm vào hệ thống.")

        except httpx.HTTPStatusError as e:
            error_detail = "Unknown error"
            try:
                error_detail = e.response.json().get("error", {}).get("message", str(e))
            except Exception:
                error_detail = str(e)
            if e.response.status_code == 400:
                 raise BadRequestException(f"Lỗi từ Facebook API khi lấy danh sách Page: {error_detail}")
            elif e.response.status_code in [401, 403]:
                 raise UnauthorizedException(f"User Token không hợp lệ hoặc không có quyền truy cập Facebook API: {error_detail}")
            else:
                 raise BadRequestException(f"Lỗi kết nối đến Facebook API ({e.response.status_code}): {error_detail}")
        except httpx.RequestError as e:
            raise BadRequestException(f"Lỗi kết nối mạng khi gọi Facebook API: {str(e)}")
        except Exception as e: # Bắt các lỗi khác như JSON decode error
            raise BadRequestException(f"Lỗi không xác định khi xử lý phản hồi từ Facebook: {str(e)}")

        # Kiểm tra xem tài khoản đã tồn tại trong hệ thống của bạn chưa
        stmt = select(SocialAccount).filter(
            SocialAccount.user_id == user_id,
            SocialAccount.platform == "facebook",
            SocialAccount.account_id == page_id_to_add
        )
        result = await db.execute(stmt)
        existing_account = result.scalars().first()
        
        # Mã hóa Page Access Token trước khi lưu
        encrypted_page_token = token_encryption.encrypt(page_access_token_to_add)
        
        if existing_account:
            # Cập nhật token và tên nếu tài khoản đã tồn tại
            existing_account.access_token = encrypted_page_token
            existing_account.account_name = page_name_to_add
            existing_account.is_active = True
            existing_account.updated_at = datetime.utcnow()
            await db.commit()
            await db.refresh(existing_account)
            return existing_account
        else:
            # Tạo mới tài khoản nếu chưa tồn tại
            social_account = SocialAccount(
                user_id=user_id,
                platform="facebook",
                account_name=page_name_to_add,
                account_id=page_id_to_add,
                access_token=encrypted_page_token,
                is_active=True
            )
            db.add(social_account)
            await db.commit()
            await db.refresh(social_account)
            return social_account
    
    @staticmethod
    def _verify_facebook_token(access_token: str, 
                               page_id: str) -> Dict[str, Any]:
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
            url = f"https://graph.facebook.com/v23.0/{page_id}"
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
    async def get_user_social_accounts(db: AsyncSession, user_id: uuid.UUID) -> list[SocialAccount]:
        """
        Lấy danh sách tài khoản mạng xã hội của người dùng.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng
            
        Returns:
            Danh sách các tài khoản mạng xã hội
        """
        stmt = select(SocialAccount).filter(SocialAccount.user_id == user_id)
        result = await db.execute(stmt)
        accounts = result.scalars().all()
        
        return accounts
    
    @staticmethod
    async def get_social_account(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID) -> Optional[SocialAccount]:
        """
        Lấy thông tin một tài khoản mạng xã hội cụ thể.
        
        Args:
            db: Database session (AsyncSession)
            account_id: ID của tài khoản mạng xã hội
            user_id: ID của người dùng
            
        Returns:
            Đối tượng SocialAccount hoặc None nếu không tìm thấy
        """
        stmt = select(SocialAccount).filter(
            SocialAccount.id == account_id,
            SocialAccount.user_id == user_id
        )
        result = await db.execute(stmt)
        account = result.scalars().first()
        
        return account
    
    @staticmethod
    async def delete_social_account(self, db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Xóa một tài khoản mạng xã hội.
        
        Args:
            db: Database session (AsyncSession)
            account_id: ID của tài khoản mạng xã hội
            user_id: ID của người dùng
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        account = await self.get_social_account(db, account_id, user_id)
        
        if not account:
            return False
        
        db.delete(account)
        await db.commit()
          