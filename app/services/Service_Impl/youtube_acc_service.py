import uuid
import secrets
import httpx
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, Dict, Any, Tuple
from urllib.parse import urlencode
import os
from dotenv import load_dotenv
# from app.models.user import User
# from app.middlewares.auth_middleware import get_current_user
import sys
from fastapi import HTTPException
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from app.models.social_account import SocialAccount
from googleapiclient.http import MediaFileUpload
from app.utils.crypto import token_encryption
from app.dto.youtube_dto import YouTubeAuthRequest, YouTubeCallbackRequest
from app.exceptions.api_exceptions import BadRequestException, UnauthorizedException
from app.services.social_account_service import ISocialAccountService
from loguru import logger
load_dotenv()

class YouTubeService(ISocialAccountService):
    """
    Service xử lý các thao tác liên quan đến tài khoản mạng xã hội YouTube.
    """
    
    # Configuration
    YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID")
    YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET")
    YOUTUBE_REDIRECT_URI = "http://localhost:8000/api/v1/youtube/oauth/callback"
    YOUTUBE_SCOPES = [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube.readonly'
    ]
    
    async def create_auth_url(db) -> Tuple[str, str]:
        """
        Tạo URL xác thực OAuth2 cho YouTube.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng trong hệ thống
            
        Returns:
            Tuple chứa (auth_url, state)
            
        Raises:
            BadRequestException: Nếu có lỗi trong quá trình tạo URL
        """
        try:
            state = secrets.token_urlsafe(32)
            
            # Lưu state vào database (có thể tạo bảng oauth_states riêng hoặc lưu tạm thời)
            # Ở đây giả sử bạn có một cách lưu trữ state, ví dụ Redis hoặc bảng tạm
            # await YouTubeService._save_oauth_state(db, state, user_id)
            
            params = {
                'client_id': YouTubeService.YOUTUBE_CLIENT_ID,
                'redirect_uri': YouTubeService.YOUTUBE_REDIRECT_URI,
                'scope': ' '.join(YouTubeService.YOUTUBE_SCOPES),
                'response_type': 'code',
                'access_type': 'offline',
                'prompt': 'consent',
                'state': state
            }
            
            auth_url = f"https://accounts.google.com/o/oauth2/auth?{urlencode(params)}"
            return auth_url, state
            
        except Exception as e:
            raise BadRequestException(f"Lỗi khi tạo URL xác thực YouTube: {str(e)}")
    
    @staticmethod
    async def add_youtube_account(
        db: AsyncSession,
        data: dict,
        user_id: uuid.UUID
    ) -> SocialAccount:
        """
        Thêm tài khoản YouTube vào hệ thống sau khi OAuth thành công.
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng trong hệ thống
            data: Dữ liệu chứa authorization code và state từ OAuth callback
        Returns:
            Đối tượng SocialAccount đã được tạo hoặc cập nhật
        Raises:
            BadRequestException: Nếu thông tin không hợp lệ hoặc token không hợp lệ
            UnauthorizedException: Nếu không có quyền truy cập
        """
        try:
            # Verify state (có thể implement logic verify state ở đây)
            # await YouTubeService._verify_oauth_state(db, data.state, user_id)
            
            # Exchange authorization code for tokens
            token_info = await YouTubeService._exchange_code_for_tokens(data['code'])
            
            # Get channel info using access token
            channel_info = await YouTubeService._get_channel_info(token_info['access_token'])
            
            # Kiểm tra xem tài khoản đã tồn tại trong hệ thống chưa
            stmt = select(SocialAccount).filter(
                SocialAccount.user_id == user_id,
                SocialAccount.platform == "youtube",
                SocialAccount.account_id == channel_info['channel_id']
            )
            result = await db.execute(stmt)
            existing_account = result.scalars().first()
            logger.info(f"Existing account: {existing_account}")
            
            # Mã hóa tokens trước khi lưu
            encrypted_access_token = token_encryption.encrypt(token_info['access_token'])
            encrypted_refresh_token = None
            if token_info.get('refresh_token'):
                encrypted_refresh_token = token_encryption.encrypt(token_info['refresh_token'])
            
            # Tính thời gian hết hạn token
            expires_at = datetime.utcnow() + timedelta(seconds=token_info.get('expires_in', 3600))
            
            if existing_account:
                # Cập nhật token và thông tin nếu tài khoản đã tồn tại
                existing_account.access_token = encrypted_access_token
                existing_account.refresh_token = encrypted_refresh_token
                existing_account.token_expires_at = expires_at
                existing_account.account_name = channel_info['channel_name']
                existing_account.is_active = True
                existing_account.updated_at = datetime.utcnow()
                await db.commit()
                await db.refresh(existing_account)
                return existing_account
            else:
                # Tạo mới tài khoản nếu chưa tồn tại
                social_account = SocialAccount(
                    user_id=user_id,
                    platform="youtube", 
                    account_name=channel_info['channel_name'],
                    account_id=channel_info['channel_id'],
                    access_token=encrypted_access_token,
                    refresh_token=encrypted_refresh_token,
                    token_expires_at=expires_at,
                    is_active=True
                )
                db.add(social_account)
                await db.commit()
                await db.refresh(social_account)
                return social_account
                
        except httpx.HTTPStatusError as e:
            error_detail = "Unknown error"
            try:
                error_detail = e.response.json().get("error_description", str(e))
            except Exception:
                error_detail = str(e)
            if e.response.status_code == 400:
                raise BadRequestException(f"Lỗi từ Google API khi xác thực YouTube: {error_detail}")
            elif e.response.status_code in [401, 403]:
                raise UnauthorizedException(f"Không có quyền truy cập YouTube API: {error_detail}")
            else:
                raise BadRequestException(f"Lỗi kết nối đến Google API ({e.response.status_code}): {error_detail}")
        except httpx.RequestError as e:
            raise BadRequestException(f"Lỗi kết nối mạng khi gọi Google API: {str(e)}")
        except Exception as e:
            raise BadRequestException(f"Lỗi không xác định khi xử lý phản hồi từ Google: {str(e)}")
    
    @staticmethod
    async def _exchange_code_for_tokens(code: str) -> Dict[str, Any]:
        """
        Đổi authorization code lấy access token và refresh token.
        
        Args:
            code: Authorization code từ OAuth callback
            
        Returns:
            Dictionary chứa token info
            
        Raises:
            httpx.HTTPStatusError: Nếu có lỗi từ Google API
        """
        token_data = {
            'code': code,
            'client_id': YouTubeService.YOUTUBE_CLIENT_ID,
            'client_secret': YouTubeService.YOUTUBE_CLIENT_SECRET,
            'redirect_uri': YouTubeService.YOUTUBE_REDIRECT_URI,
            'grant_type': 'authorization_code'
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post('https://oauth2.googleapis.com/token', data=token_data)
            response.raise_for_status()
            return response.json()
    
    @staticmethod
    async def _get_channel_info(access_token: str) -> Dict[str, str]:
        """
        Lấy thông tin kênh YouTube từ access token.
        
        Args:
            access_token: YouTube access token
            
        Returns:
            Dictionary chứa channel_id và channel_name
            
        Raises:
            BadRequestException: Nếu không tìm thấy kênh hoặc token không hợp lệ
        """
        headers = {'Authorization': f'Bearer {access_token}'}
        url = 'https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true'
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            data = response.json()
            
            if not data.get('items'):
                raise BadRequestException("Không tìm thấy kênh YouTube nào")
            
            channel = data['items'][0]
            return {
                'channel_id': channel['id'],
                'channel_name': channel['snippet']['title']
            }
    
    @staticmethod
    async def get_valid_token(
        db: AsyncSession, 
        user_id: uuid.UUID, 
        account_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        """
        Lấy access token hợp lệ, tự động refresh nếu cần.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng
            account_id: ID của tài khoản YouTube
            
        Returns:
            Dictionary chứa token info hoặc None nếu không tìm thấy
        """
        account = await YouTubeService.get_social_account(db=db, user_id=user_id, account_id=account_id)
        logger.info(f"Account info: {account}")
        
        if not account or not account.access_token:
            return None
        
        # Giải mã token
        try:
            access_token = token_encryption.decrypt(account.access_token)
        except Exception:
            return None
        
        # Kiểm tra token còn hạn không
        if account.token_expires_at and datetime.utcnow() < account.token_expires_at:
            return {
                'access_token': access_token,
                'channel_name': account.account_name,
                'channel_id': account.account_id
            }
        
        # Thử refresh token nếu có
        if account.refresh_token:
            try:
                refresh_token = token_encryption.decrypt(account.refresh_token)
                new_token_info = await YouTubeService._refresh_access_token(refresh_token)
                
                if new_token_info:
                    # Cập nhật token mới vào database
                    encrypted_access_token = token_encryption.encrypt(new_token_info['access_token'])
                    expires_at = datetime.utcnow() + timedelta(seconds=new_token_info.get('expires_in', 3600))
                    
                    account.access_token = encrypted_access_token
                    account.token_expires_at = expires_at
                    account.updated_at = datetime.utcnow()
                    await db.commit()
                    
                    return {
                        'access_token': new_token_info['access_token'],
                        'channel_name': account.account_name,
                        'channel_id': account.account_id
                    }
            except Exception:
                pass
        
        return None
    
    @staticmethod
    async def _refresh_access_token(refresh_token: str) -> Optional[Dict[str, Any]]:
        """
        Refresh access token sử dụng refresh token.
        
        Args:
            refresh_token: Refresh token
            
        Returns:
            Dictionary chứa token info mới hoặc None nếu thất bại
        """
        token_data = {
            'refresh_token': refresh_token,
            'client_id': YouTubeService.YOUTUBE_CLIENT_ID,
            'client_secret': YouTubeService.YOUTUBE_CLIENT_SECRET,
            'grant_type': 'refresh_token'
        }
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post('https://oauth2.googleapis.com/token', data=token_data)
                response.raise_for_status()
                return response.json()
        except Exception:
            return None
    
    @staticmethod
    async def get_user_social_accounts(db: AsyncSession, user_id: uuid.UUID) -> list[SocialAccount]:
        """
        Lấy danh sách tài khoản YouTube của người dùng.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng
            
        Returns:
            Danh sách các tài khoản YouTube
        """
        stmt = select(SocialAccount).filter(
            SocialAccount.user_id == user_id,
            SocialAccount.platform == "youtube"
        )
        result = await db.execute(stmt)
        accounts = result.scalars().all()
        
        return accounts
    
    @staticmethod
    async def get_social_account(db: AsyncSession, 
                                 user_id: uuid.UUID, 
                                 account_id: uuid.UUID=None) -> Optional[SocialAccount]:
        """
        Lấy thông tin một tài khoản YouTube cụ thể.
        
        Args:
            db: Database session (AsyncSession)
            account_id: ID của tài khoản YouTube
            user_id: ID của người dùng
            
        Returns:
            Đối tượng SocialAccount hoặc None nếu không tìm thấy
        """
        stmt = select(SocialAccount).filter(
            SocialAccount.id == account_id,
            SocialAccount.user_id == user_id,
            SocialAccount.platform == "youtube"
        )
        result = await db.execute(stmt)
        account = result.scalars().first()
        
        return account
    
    @staticmethod
    async def delete_social_account(db: AsyncSession, user_id: uuid.UUID, account_id: uuid.UUID=None) -> bool:
        """
        Xóa một tài khoản YouTube.
        
        Args:
            db: Database session (AsyncSession)
            account_id: ID của tài khoản YouTube
            user_id: ID của người dùng
            
        Returns:
            True nếu xóa thành công, False nếu không tìm thấy
        """
        account = await YouTubeService.get_social_account(db, user_id, account_id)
        
        if not account:
            return False
        
        await db.delete(account)
        await db.commit()
        return True
    
    @staticmethod
    async def upload_video(
        db: AsyncSession,
        user_id: uuid.UUID,
        account_id: uuid.UUID,
        video_path: str,
        title: str,
        description: str,
        tags: list,
        privacy_status: str = "private"
    ) -> Dict[str, Any]:
        """
        Upload video lên YouTube.
        
        Args:
            db: Database session (AsyncSession)
            user_id: ID của người dùng
            account_id: ID của tài khoản YouTube
            video_path: Đường dẫn file video
            title: Tiêu đề video
            description: Mô tả video
            tags: Danh sách tags
            privacy_status: Trạng thái riêng tư (private, public, unlisted)
            
        Returns:
            Dictionary chứa thông tin video đã upload
            
        Raises:
            UnauthorizedException: Nếu không có quyền truy cập
            BadRequestException: Nếu upload thất bại
        """
        token_info = await YouTubeService.get_valid_token(db=db,user_id=user_id, account_id=account_id)
        if not token_info:
            raise UnauthorizedException("YouTube không được kết nối hoặc token đã hết hạn")
        
        credentials = Credentials(token=token_info['access_token'])
        youtube = build('youtube', 'v3', credentials=credentials)
        try:
            # Sử dụng Google API Client Library để upload
            # Ở đây tôi sẽ sử dụng HTTP API trực tiếp vì đơn giản hơn với async
            headers = {
                'Authorization': f'Bearer {token_info["access_token"]}',
                'Content-Type': 'application/json'
            }
            # Chuẩn bị metadata
            body = {
                'snippet': {
                    'title': title,
                    'description': description,
                    'tags': tags,
                    'categoryId': '22'  # People & Blogs
                },
                'status': {
                    'privacyStatus': privacy_status
                }
            }
            media = MediaFileUpload(
                video_path,
                chunksize=-1,
                resumable=True,
                mimetype='video/*'
            )
            
            insert_request = youtube.videos().insert(
                part=','.join(body.keys()),
                body=body,
                media_body=media
            )
        
            response = None
            while response is None:
                status, response = insert_request.next_chunk()
            
            if 'id' not in response:
                raise HTTPException(status_code=500, detail=f"Upload failed: {response}")
            
            return {
                'video_id': response['id'],
                'video_url': f"https://www.youtube.com/watch?v={response['id']}",
                'channel_name': token_info['channel_name'],
                'title': title,
                'status': 'uploaded'
            }
                
        except Exception as e:
            raise BadRequestException(f"Lỗi khi upload video lên YouTube: {str(e)}")