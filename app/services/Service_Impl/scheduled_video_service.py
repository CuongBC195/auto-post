# import os
# import uuid
# from datetime import datetime
# from typing import Optional, List
# from sqlalchemy.ext.asyncio import AsyncSession
# from sqlalchemy import select
# # from app.models.scheduled_video import ScheduledVideo
# from app.exceptions.api_exceptions import BadRequestException
# from supabase import create_client, Client
# from loguru import logger

# class ScheduledVideoService:
#     # def __init__(self):
#     #     self.supabase_url = os.getenv("SUPABASE_URL")
#     #     self.supabase_key = os.getenv("SUPABASE_KEY")
#     #     self.supabase = create_client(self.supabase_url, self.supabase_key)
    
#     async def upload_to_supabase(self, file_path: str, filename: str) -> str:
#         """Upload video to Supabase storage and return public URL"""
#         try:
#             # Read file content
#             with open(file_path, 'rb') as f:
#                 file_content = f.read()
            
#             # Upload to Supabase
#             unique_filename = f"{uuid.uuid4().hex}_{filename}"
#             result = self.supabase.storage.from_("videos").upload(
#                 path=unique_filename,
#                 file=file_content,
#                 file_options={"content-type": "video/mp4"}
#             )
            
#             # Get public URL
#             public_url = self.supabase.storage.from_("videos").get_public_url(unique_filename)
#             return public_url
            
#         except Exception as e:
#             logger.error(f"Error uploading to Supabase: {str(e)}")
#             raise BadRequestException(f"Failed to upload video: {str(e)}")
    
#     async def create_scheduled_video(
#         self,
#         db: AsyncSession,
#         user_id: uuid.UUID,
#         account_id: uuid.UUID,
#         title: str,
#         description: str,
#         tags: str,
#         privacy_status: str,
#         video_url: str,
#         video_filename: str,
#         scheduled_time: datetime
#     ) -> ScheduledVideo:
#         """Create a new scheduled video entry"""
#         try:
#             scheduled_video = ScheduledVideo(
#                 user_id=user_id,
#                 account_id=account_id,
#                 title=title,
#                 description=description,
#                 tags=tags,
#                 privacy_status=privacy_status,
#                 video_url=video_url,
#                 video_filename=video_filename,
#                 scheduled_time=scheduled_time
#             )
            
#             db.add(scheduled_video)
#             await db.commit()
#             await db.refresh(scheduled_video)
#             return scheduled_video
            
#         except Exception as e:
#             await db.rollback()
#             logger.error(f"Error creating scheduled video: {str(e)}")
#             raise BadRequestException(f"Failed to create scheduled video: {str(e)}")
    
#     async def get_pending_videos(
#         self,
#         db: AsyncSession,
#         limit: int = 10
#     ) -> List[ScheduledVideo]:
#         """Get list of pending videos that are due for upload"""
#         try:
#             current_time = datetime.utcnow()
#             stmt = select(ScheduledVideo).filter(
#                 ScheduledVideo.status == "pending",
#                 ScheduledVideo.scheduled_time <= current_time
#             ).limit(limit)
            
#             result = await db.execute(stmt)
#             return result.scalars().all()
            
#         except Exception as e:
#             logger.error(f"Error getting pending videos: {str(e)}")
#             raise BadRequestException(f"Failed to get pending videos: {str(e)}")
    
#     async def update_video_status(
#         self,
#         db: AsyncSession,
#         video_id: uuid.UUID,
#         status: str,
#         youtube_video_id: Optional[str] = None,
#         youtube_url: Optional[str] = None
#     ) -> ScheduledVideo:
#         """Update video status and YouTube information"""
#         try:
#             stmt = select(ScheduledVideo).filter(ScheduledVideo.id == video_id)
#             result = await db.execute(stmt)
#             video = result.scalars().first()
            
#             if not video:
#                 raise BadRequestException("Video not found")
            
#             video.status = status
#             if youtube_video_id:
#                 video.youtube_video_id = youtube_video_id
#             if youtube_url:
#                 video.youtube_url = youtube_url
            
#             await db.commit()
#             await db.refresh(video)
#             return video
            
#         except Exception as e:
#             await db.rollback()
#             logger.error(f"Error updating video status: {str(e)}")
#             raise BadRequestException(f"Failed to update video status: {str(e)}")
    
#     async def get_user_scheduled_videos(
#         self,
#         db: AsyncSession,
#         user_id: uuid.UUID
#     ) -> List[ScheduledVideo]:
#         """Get all scheduled videos for a user"""
#         try:
#             stmt = select(ScheduledVideo).filter(
#                 ScheduledVideo.user_id == user_id
#             ).order_by(ScheduledVideo.scheduled_time.desc())
            
#             result = await db.execute(stmt)
#             return result.scalars().all()
            
#         except Exception as e:
#             logger.error(f"Error getting user scheduled videos: {str(e)}")
#             raise BadRequestException(f"Failed to get scheduled videos: {str(e)}") 