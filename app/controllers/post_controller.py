# from typing import List, Optional
# from uuid import UUID

# from fastapi import APIRouter, Depends, HTTPException, status, Query
# from sqlalchemy.ext.asyncio import AsyncSession

# from app.configs.settings import settings
# from app.database.database import get_db
# from app.models.post import Post
# from app.schemas.post_schema import PostCreate, PostResponse, PostUpdate, ContentGenerationRequest
# from app.schemas.schedule_schema import PostScheduleRequest, PlatformPostResponse
# from app.middlewares.auth_middleware import get_current_user
# from app.services.post_service import PostService

# router = APIRouter()


# @router.post("/", response_model=PostResponse, status_code=status.HTTP_201_CREATED)
# async def create_post(
#     data: PostCreate,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user),
# ):
#     """
#     Tạo mới một bản ghi `Post`.

#     Body (PostCreate):
#         prompt_for_content (str, optional): Prompt để sinh nội dung.
#         platform (str): Nền tảng chính (facebook, instagram, ...).
#         brand_name (str, optional): Tên thương hiệu.
#         ... (các trường khác xem PostCreate)

#     Trả về: PostResponse
#     """
#     post = await PostService.create(db, current_user.id, data.dict(exclude_unset=True))
#     return post


# @router.get("/", response_model=List[PostResponse])
# async def list_posts(
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user),
#     skip: int = Query(0, ge=0),
#     limit: int = Query(100, ge=1, le=100),
#     brand_name: Optional[str] = None,
# ):
#     """
#     Lấy danh sách bài đăng của user hiện tại.

#     Query:
#         skip (int): Số bản ghi bỏ qua (mặc định 0).
#         limit (int): Số bản ghi tối đa trả về (1-100).
#         brand_name (str, optional): Lọc theo thương hiệu.

#     Trả về: List[PostResponse]
#     """
#     posts = await PostService.list_all(db, current_user.id, skip, limit, brand_name)
#     return posts


# @router.get("/{post_id}", response_model=PostResponse)
# async def get_post(
#     post_id: UUID,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user)
# ):
#     """
#     Lấy chi tiết một post.

#     Path:
#         post_id (UUID): ID của bài đăng.

#     Trả về: PostResponse
#     """
#     post = await PostService.get(db, post_id, current_user.id)
#     return post


# @router.put("/{post_id}", response_model=PostResponse)
# async def update_post(
#     post_id: UUID,
#     data: PostUpdate,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user),
# ):
#     """
#     Cập nhật nội dung/thông tin post.

#     Path:
#         post_id (UUID)
#     Body (PostUpdate): gửi các trường muốn thay đổi (final_content, brand_name, ...)

#     Trả về: PostResponse
#     """
#     post = await PostService.update(db, post_id, current_user.id, data.dict(exclude_unset=True))
#     return post


# @router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
# async def delete_post(
#     post_id: UUID,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user)
# ):
#     """
#     Xoá bài đăng theo ID.

#     Path: post_id (UUID)
#     """
#     await PostService.delete(db, post_id, current_user.id)


# @router.post("/{post_id}/generate-content", response_model=PostResponse)
# async def generate_content(
#     post_id: UUID,
#     request: ContentGenerationRequest,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user)
# ):
#     """
#     Gọi OpenAI để sinh nội dung và lưu vào `generated_content`.

#     Path: post_id (UUID)
#     Body (ContentGenerationRequest):
#         model (str): Tên model (gpt-4o, gemini...).
#         temperature (float): Độ ngẫu nhiên 0-1.
#         platform_specific_data (dict, optional): JSON hướng dẫn thêm (ví dụ post_format="reel").

#     Trả về: PostResponse (trong đó đã có trường generated_content)
#     """
#     post = await PostService.generate_content(
#         db,
#         post_id,
#         current_user.id,
#         model=request.model,
#         temperature=request.temperature,
#         platform_specific_data=request.platform_specific_data
#     )
#     return post


# @router.post("/{post_id}/use-generated-content", response_model=PostResponse)
# async def use_generated_content(
#     post_id: UUID,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user)
# ):
#     """
#     Sao chép `generated_content` thành `final_content` cho post.

#     Path: post_id (UUID)

#     Trả về: PostResponse
#     """
#     post = await PostService.use_generated_content(db, post_id, current_user.id)
#     return post


# @router.post("/{post_id}/schedule", response_model=List[PlatformPostResponse])
# async def schedule_post(
#     post_id: UUID,
#     request: PostScheduleRequest,
#     db: AsyncSession = Depends(get_db),
#     current_user=Depends(get_current_user)
# ):
#     """Lập lịch đăng bài lên nhiều tài khoản nền tảng (platform_posts).

#     Body gửi danh sách `items` – mỗi item chứa `social_account_id`, `platform`, `scheduled_at`, `platform_specific_data`.
#     Backend tạo các bản ghi `PlatformPost` ở trạng thái `scheduled`.
#     """
#     platform_posts = await PostService.schedule_posts(
#         db,
#         post_id,
#         current_user.id,
#         [item.dict() for item in request.items]
#     )
#     return platform_posts
