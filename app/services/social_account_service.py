import uuid
import requests
import httpx  # Thêm thư viện httpx
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Dict, Any

from app.models.social_account import SocialAccount
from app.utils.crypto import token_encryption
from app.dto.social_account_dto import FacebookTokenRequest, PlatformEnum
from app.exceptions.api_exceptions import BadRequestException, UnauthorizedException


class SocialAccountService:
    """
    Service xử lý các thao tác liên quan đến tài khoản mạng xã hội.
    """
    
    @staticmethod
    async def add_facebook_account(
        db: AsyncSession,
        user_id: uuid.UUID,
        data: FacebookTokenRequest  # DTO giờ chứa user_access_token và platform
    ) -> SocialAccount:
        """
        Thêm tài khoản Facebook Page hoặc Instagram Business Account vào hệ thống.
        1. Lấy User ID từ API /me.
        2. Lấy danh sách Page từ API /accounts.
        3. Chọn Facebook Page đầu tiên.
        4. Nếu platform là 'instagram', lấy Instagram Business Account liên kết với Page đó.
        5. Lưu thông tin tài khoản (Facebook Page hoặc Instagram Account).
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng (trong hệ thống của chúng ta, không phải Facebook User ID)
            data: Dữ liệu chứa User Access Token và platform (facebook/instagram)
            
        Returns:
            Đối tượng SocialAccount đã được tạo hoặc cập nhật
            
        Raises:
            BadRequestException: Nếu thông tin không hợp lệ, không tìm thấy tài khoản (Page/Instagram), hoặc token không hợp lệ.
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
                
                print(f"Đã chọn Facebook Page đầu tiên: ID='{page_id_to_add}', Name='{page_name_to_add}'. Sẽ xử lý dựa trên platform: {data.platform.value}")

                # Bước 3: Xử lý dựa trên platform
                if data.platform == PlatformEnum.INSTAGRAM:
                    if not page_access_token_to_add: # Cần Page Access Token để lấy IG account
                        raise BadRequestException(f"Không có Page Access Token cho Facebook Page ID: {first_page_info.get('id')}, không thể lấy thông tin Instagram Account.")

                    print(f"Platform là Instagram. Đang lấy Instagram Business Account liên kết với Facebook Page ID: {first_page_info.get('id')}")
                    ig_account_url = f"https://graph.facebook.com/{fb_api_version}/{first_page_info.get('id')}"
                    # Yêu cầu trường instagram_business_account và các sub-fields của nó
                    ig_account_params = {
                        "access_token": page_access_token_to_add, # Sử dụng Page Access Token
                        "fields": "instagram_business_account{id,username,name,profile_picture_url}" 
                    }
                    
                    print(f"Đang gọi API Facebook: GET {ig_account_url} với Page token để lấy IG account")
                    ig_response = await client.get(ig_account_url, params=ig_account_params)
                    ig_response.raise_for_status() # Ném lỗi nếu HTTP status là 4xx hoặc 5xx
                    ig_data = ig_response.json()

                    if "instagram_business_account" not in ig_data or not ig_data["instagram_business_account"]:
                        raise BadRequestException(f"Facebook Page (ID: {first_page_info.get('id')}, Tên: '{first_page_info.get('name')}') không có Instagram Business Account nào được liên kết, hoặc token thiếu quyền (cần instagram_basic, pages_show_list). Hãy đảm bảo tài khoản Instagram là tài khoản doanh nghiệp và đã kết nối đúng với Trang Facebook.")
                    
                    ig_business_account = ig_data["instagram_business_account"]
                    ig_account_id_val = ig_business_account.get("id")
                    ig_username_val = ig_business_account.get("username") # Ưu tiên username
                    ig_name_val = ig_business_account.get("name") # Tên hiển thị, có thể dùng nếu username không có

                    if not ig_account_id_val:
                        raise BadRequestException(f"Không thể lấy được ID của Instagram Business Account từ Page (ID: {first_page_info.get('id')}). Dữ liệu API có thể không đầy đủ.")
                    
                    # Cập nhật thông tin để lưu là của Instagram
                    page_id_to_add = ig_account_id_val       # Đây sẽ là Instagram Business Account ID
                    page_name_to_add = ig_username_val if ig_username_val else ig_name_val # Ưu tiên username
                    # page_access_token_to_add vẫn là của Facebook Page, vì nó dùng để quản lý IG

                    print(f"Đã lấy thông tin Instagram Account: ID={page_id_to_add}, Username/Name='{page_name_to_add}'")
                else: # Platform là Facebook
                    print(f"Platform là Facebook. Sử dụng thông tin Facebook Page: ID={page_id_to_add}, Name='{page_name_to_add}'")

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
            SocialAccount.platform == data.platform.value,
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
                platform=data.platform.value,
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
    async def delete_social_account(db: AsyncSession, account_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        """
        Xóa một tài khoản mạng xã hội.
        
        Args:
            db: Database session (AsyncSession)
            account_id: ID của tài khoản mạng xã hội
            user_id: ID của người dùng
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        account = await SocialAccountService.get_social_account(db, account_id, user_id)
        
        if not account:
            return False
        
        db.delete(account)
        await db.commit()
        
        return True
