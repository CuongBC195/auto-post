import uuid
from typing import Optional
from pydantic import BaseModel, HttpUrl


class UserSyncUrlCreate(BaseModel):
    url: str
    is_active: bool = True


class UserSyncUrlUpdate(BaseModel):
    url: Optional[str] = None
    is_active: Optional[bool] = None


class UserSyncUrlRead(BaseModel):
    user_id: uuid.UUID
    url: str
    is_active: bool

    class Config:
        from_attributes = True
