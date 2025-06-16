# from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
# from sqlalchemy.ext.asyncio import AsyncSession
# from typing import Optional
# import uuid
# import os
# import tempfile
# from datetime import datetime
# from app.database.database import get_db
# from app.services.Service_Impl.scheduled_video_service import ScheduledVideoService
# from app.dto.response import SuccessResponse, ErrorResponse
# from app.middlewares.auth_middleware import get_current_user
# from app.models.user import User
# from loguru import logger

# router = APIRouter()
# service = ScheduledVideoService()

# @router.post("/", response_model=SuccessResponse)
# async def create_scheduled_video(
#     account_id: uuid.UUID = Form(...),
#     title: str = Form(...),
#     description: Optional[str] = Form(None),
#     tags: Optional[str] = Form(None),
#     privacy_status: str = Form("private"),
#     scheduled_time: datetime = Form(...),
#     video_file: UploadFile = File(...),
#     db: AsyncSession = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     try:
#         # Lưu file tạm
#         suffix = os.path.splitext(video_file.filename)[1]
#         with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
#             temp_file.write(await video_file.read())
#             temp_path = temp_file.name
#         # Upload lên Supabase
#         video_url = await service.upload_to_supabase(temp_path, video_file.filename)
#         # Xóa file tạm
#         os.unlink(temp_path)
#         # Lưu vào DB
#         scheduled = await service.create_scheduled_video(
#             db=db,
#             user_id=current_user.id,
#             account_id=account_id,
#             title=title,
#             description=description or "",
#             tags=tags or "",
#             privacy_status=privacy_status,
#             video_url=video_url,
#             video_filename=video_file.filename,
#             scheduled_time=scheduled_time
#         )
#         return SuccessResponse(data={"id": str(scheduled.id)}, message="Tạo lịch đăng video thành công")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.get("/", response_model=SuccessResponse)
# async def list_scheduled_videos(
#     db: AsyncSession = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     try:
#         videos = await service.get_user_scheduled_videos(db, current_user.id)
#         data = [
#             {
#                 "id": str(v.id),
#                 "title": v.title,
#                 "scheduled_time": v.scheduled_time,
#                 "status": v.status,
#                 "youtube_url": v.youtube_url
#             } for v in videos
#         ]
#         return SuccessResponse(data={"schedules": data}, message="Lấy danh sách lịch đăng thành công")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.get("/{schedule_id}", response_model=SuccessResponse)
# async def get_scheduled_video_detail(
#     schedule_id: uuid.UUID,
#     db: AsyncSession = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     try:
#         videos = await service.get_user_scheduled_videos(db, current_user.id)
#         video = next((v for v in videos if str(v.id) == str(schedule_id)), None)
#         if not video:
#             raise HTTPException(status_code=404, detail="Không tìm thấy lịch đăng")
#         data = {
#             "id": str(video.id),
#             "title": video.title,
#             "description": video.description,
#             "tags": video.tags,
#             "privacy_status": video.privacy_status,
#             "scheduled_time": video.scheduled_time,
#             "status": video.status,
#             "youtube_url": video.youtube_url
#         }
#         return SuccessResponse(data=data, message="Lấy chi tiết lịch đăng thành công")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))

# @router.delete("/{schedule_id}", response_model=SuccessResponse)
# async def delete_scheduled_video(
#     schedule_id: uuid.UUID,
#     db: AsyncSession = Depends(get_db),
#     current_user: User = Depends(get_current_user)
# ):
#     try:
#         videos = await service.get_user_scheduled_videos(db, current_user.id)
#         video = next((v for v in videos if str(v.id) == str(schedule_id)), None)
#         if not video:
#             raise HTTPException(status_code=404, detail="Không tìm thấy lịch đăng")
#         await db.delete(video)
#         await db.commit()
#         return SuccessResponse(data={"deleted_id": str(schedule_id)}, message="Xóa lịch đăng thành công")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e)) 