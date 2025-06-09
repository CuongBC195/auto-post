# Import tất cả các model
from app.models.user import User
from app.models.media_asset import MediaAsset
from app.models.social_account import SocialAccount
from app.models.post import Post
from app.models.post_media import PostMedia
from app.models.platform_post import PlatformPost
from app.models.youtube_metadata import YouTubeMetadata
from app.models.scheduled_video import ScheduledVideo

# Không cần định nghĩa relationship ở đây nữa vì đã được định nghĩa trong từng model
