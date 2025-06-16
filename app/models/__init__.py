# Import tất cả các model
from app.models.user import User
from app.models.media_asset import MediaAsset
from app.models.social_account import SocialAccount
from app.models.platform_post import PlatformPost
from app.models.youtube_metadata import YouTubeMetadata
from app.models.platform_post_media_asset import platform_post_media_asset

# Không cần định nghĩa relationship ở đây nữa vì đã được định nghĩa trong từng model
