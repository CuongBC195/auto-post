from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PostBase(BaseModel):
    prompt_for_content: Optional[str] = None
    generated_content: Optional[str] = None
    final_content: Optional[str] = None
    brand_name: Optional[str] = None
    platform_specific_data: Optional[dict] = None
    facebook_post_format: Optional[str] = None
    youtube_title: Optional[str] = None
    youtube_description: Optional[str] = None
    youtube_tags: Optional[List[str]] = None
    image_media_id: Optional[UUID] = None
    video_media_id: Optional[UUID] = None
    thumbnail_media_id: Optional[UUID] = None


class PostCreate(PostBase):
    prompt_for_content: str

class PostUpdate(PostBase):
    pass


class PostResponse(PostBase):
    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True



class ContentGenerationRequest(BaseModel):
    model: str = Field(default="gpt-4o-mini", description="OpenAI model to use")
    temperature: float = Field(default=0.8, ge=0.0, le=1.0, description="Controls randomness (0-1)")
    platform_specific_data: Optional[dict] = None
