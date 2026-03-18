from __future__ import annotations
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from zoneinfo import ZoneInfo

from app.database.database import Base


def now_vn_naive() -> datetime:
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).replace(tzinfo=None)


class IgnoredConversation(Base):
    __tablename__ = "ignored_conversations"
    __table_args__ = (
        UniqueConstraint("platform", "platform_account_id", "thread_id", name="uq_ignored_conv_pk"),
    )

    id = Column(PGUUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Owner of the bot/page
    user_id = Column(PGUUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Platform: 'zalo_oa', 'messenger'
    platform = Column(String, nullable=False, index=True)
    
    # ID of the Page (Facebook) or OA (Zalo)
    platform_account_id = Column(String, nullable=False, index=True)
    
    # ID of the user/thread being ignored (PSID for FB, UserID for Zalo)
    thread_id = Column(String, nullable=False, index=True)
    
    name = Column(String, nullable=True)  # Name of user/thread for display
    
    created_at = Column(DateTime, default=now_vn_naive)
    updated_at = Column(DateTime, default=now_vn_naive, onupdate=now_vn_naive)
