import asyncio
import logging
from typing import Optional

from app.celery_app import celery_app
from app.configs.settings import settings
from app.database.database import async_session
from app.models.social_account import SocialAccount
from app.services.chatbot_reply_service import generate_reply_for_messenger
from app.utils.crypto import token_encryption
import httpx
from sqlalchemy import select

try:
    import redis
except Exception:  # pragma: no cover
    redis = None

logger = logging.getLogger(__name__)


def _get_loop() -> asyncio.AbstractEventLoop:
    try:
        return asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop


async def _async_generate_and_send(user_id: str, page_id: str, psid: str, message_text: str) -> dict:
    async with async_session() as db:
        # Generate reply via shared service
        reply: Optional[str] = await generate_reply_for_messenger(
            db=db,
            user_id=user_id,
            page_id=page_id,
            psid=psid,
            message_text=message_text,
        )
        if not reply:
            return {"status": "skipped", "reason": "no_reply"}

        # Resolve Page Access Token by page_id
        stmt = select(SocialAccount).where(
            SocialAccount.platform == "facebook",
            SocialAccount.account_id == page_id,
            SocialAccount.is_active == True,
        )
        res = await db.execute(stmt)
        acc: SocialAccount | None = res.scalars().first()
        if not acc or not acc.access_token:
            return {"status": "error", "reason": "page_token_missing"}
        try:
            page_token = token_encryption.decrypt(acc.access_token)
        except Exception:
            return {"status": "error", "reason": "page_token_decrypt_failed"}

        # Send reply to PSID
        url = f"{settings.FACEBOOK_API_BASE_URL}/me/messages"
        payload = {
            "recipient": {"id": psid},
            "message": {"text": reply},
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(url, params={"access_token": page_token}, json=payload)
            r.raise_for_status()

        return {"status": "sent"}


@celery_app.task(name="generate_and_send_messenger_reply", bind=True, autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={"max_retries": 3})
def generate_and_send_messenger_reply(self, user_id: str, page_id: str, psid: str, message_text: str, mid: Optional[str] = None):
    # Idempotency with Redis SETNX(mid)
    release_key = None
    if redis and mid:
        try:
            r = redis.from_url(settings.CELERY_BROKER_URL)
            key = f"messenger:mid:{mid}"
            ok = r.set(key, "1", nx=True, ex=60 * 60 * 24 * 2)  # 48h TTL
            if not ok:
                return {"status": "skipped", "reason": "duplicate_mid"}
            release_key = key
        except Exception:
            pass

    loop = _get_loop()
    try:
        result = loop.run_until_complete(_async_generate_and_send(user_id, page_id, psid, message_text))
        return result
    finally:
        # Do not delete key to keep dedup window
        pass
