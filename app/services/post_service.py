# from typing import List, Sequence, Optional
# from uuid import UUID
# from sqlalchemy.ext.asyncio import AsyncSession
# from sqlalchemy import select
# from datetime import datetime
# from fastapi import HTTPException, status

# from app.models.post import Post
# from app.services.openai_service import OpenAIService
# from app.models.platform_post import PlatformPost

# class PostService:
#     """Service layer cho các thao tác CRUD Post"""

#     @staticmethod
#     async def create(db: AsyncSession, user_id: UUID, data: dict) -> Post:
#         post = Post(user_id=user_id, **data)
#         db.add(post)
#         await db.commit()
#         await db.refresh(post)
#         return post

#     @staticmethod
#     async def list_all(
#         db: AsyncSession, 
#         user_id: UUID,
#         skip: int = 0,
#         limit: int = 100,
#         brand_name: Optional[str] = None
#     ) -> Sequence[Post]:
#         query = select(Post).where(Post.user_id == user_id)
#         if brand_name:
#             query = query.where(Post.brand_name == brand_name)
#         query = query.offset(skip).limit(limit)
#         result = await db.execute(query)
#         return result.scalars().all()

#     @staticmethod
#     async def get(db: AsyncSession, post_id: UUID, user_id: UUID) -> Post:
#         post: Post | None = await db.get(Post, post_id)
#         if not post or post.user_id != user_id:
#             raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found")
#         return post

#     @staticmethod
#     async def update(db: AsyncSession, post_id: UUID, user_id: UUID, data: dict) -> Post:
#         post = await PostService.get(db, post_id, user_id)
#         for k, v in data.items():
#             setattr(post, k, v)
#         await db.commit()
#         await db.refresh(post)
#         return post

#     @staticmethod
#     async def delete(db: AsyncSession, post_id: UUID, user_id: UUID) -> None:
#         post = await PostService.get(db, post_id, user_id)
#         await db.delete(post)
#         await db.commit()

#     @staticmethod
#     async def generate_content(
#         db: AsyncSession,
#         post_id: UUID,
#         user_id: UUID,
#         model: str = "gpt-4o-mini",
#         temperature: float = 0.8,
#         platform_specific_data: Optional[dict] = None
#     ) -> Post:
#         """Generate content using OpenAI for a specific post"""
#         post = await PostService.get(db, post_id, user_id)
        
#         if not post.prompt_for_content:
#             raise HTTPException(
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 detail="No prompt provided for content generation"
#             )

#         # Generate content for each platform
#         generated_content = await OpenAIService.generate_content(
#             prompt=post.prompt_for_content,
#             model=model,
#             temperature=temperature,
#             brand_name=post.brand_name,
#             platform_specific_data=platform_specific_data,
#         )

#         # Update post with generated content
#         post.generated_content = generated_content
#         await db.commit()
#         await db.refresh(post)
#         return post

#     @staticmethod
#     async def schedule_posts(
#         db: AsyncSession,
#         post_id: UUID,
#         user_id: UUID,
#         items: list,
#     ) -> list[PlatformPost]:
#         """Lập lịch đăng bài cho nhiều nền tảng.

#         Args:
#             post_id: ID bài Post gốc.
#             items: List dict chứa social_account_id, platform, scheduled_at, platform_specific_data.
#         Returns: List PlatformPost đã tạo.
#         """
#         # Ensure post belongs to user
#         post = await PostService.get(db, post_id, user_id)

#         created_items: list[PlatformPost] = []
#         for item in items:
#             pp = PlatformPost(
#                 post_id=post_id,
#                 social_account_id=item["social_account_id"],
#                 platform=item.get("platform"),
#                 scheduled_at=item.get("scheduled_at"),
#                 platform_specific_data=item.get("platform_specific_data"),
#                 status="scheduled",
#                 created_at=datetime.utcnow(),
#             )
#             db.add(pp)
#             created_items.append(pp)
#         await db.commit()
#         # refresh to get IDs
#         for pp in created_items:
#             await db.refresh(pp)
#         return created_items

#     @staticmethod
#     async def use_generated_content(
#         db: AsyncSession,
#         post_id: UUID,
#         user_id: UUID
#     ) -> Post:
#         """Use the generated content as final content"""
#         post = await PostService.get(db, post_id, user_id)
        
#         if not post.generated_content:
#             raise HTTPException(
#                 status_code=status.HTTP_400_BAD_REQUEST,
#                 detail="No generated content available"
#             )

#         post.final_content = post.generated_content
#         await db.commit()
#         await db.refresh(post)
#         return post
