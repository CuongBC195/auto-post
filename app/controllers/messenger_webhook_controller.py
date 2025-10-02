import hmac
import hashlib
import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import httpx

from app.database.database import get_db
from app.configs.settings import settings
from app.models.social_account import SocialAccount
from app.models.messenger_message import MessengerMessage
from app.models.messenger_bot_config import MessengerBotConfig
from app.models.user import User
from app.services.chatbot_service import ChatbotService
from app.utils.crypto import token_encryption
from app.repositories.user_chatbot_subscription_repository import UserChatbotSubscriptionRepository
from app.models.chatbot_plan import ChatbotPlan  # for typing/loading services
from app.middlewares.subscription_middleware import check_active_subscription

router = APIRouter()

FACEBOOK_API_BASE_URL = settings.FACEBOOK_API_BASE_URL
VERIFY_TOKEN: Optional[str] = getattr(settings, "FACEBOOK_VERIFY_TOKEN", None)
APP_SECRET: Optional[str] = getattr(settings, "FACEBOOK_APP_SECRET", None)


def _verify_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    if not signature_header or not APP_SECRET:
        # If no signature or secret configured, skip verification
        return True
    try:
        method, signature_hash = signature_header.split("=", 1)
        if method != "sha256":
            return False
        expected = hmac.new(APP_SECRET.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature_hash, expected)
    except Exception:
        return False


async def _get_user_and_page_token_by_page_id(db: AsyncSession, page_id: str) -> tuple[User | None, str | None, SocialAccount | None]:
    stmt = select(SocialAccount).where(
        SocialAccount.platform == "facebook",
        SocialAccount.account_id == page_id,
        SocialAccount.is_active == True,
    )
    result = await db.execute(stmt)
    acc: SocialAccount | None = result.scalars().first()
    if not acc:
        return None, None, None
    # Return persisted User object from DB
    user: User | None = await db.get(User, acc.user_id)
    return user, token_encryption.decrypt(acc.access_token) if acc.access_token else None, acc


async def _get_scopes_from_subscription(db: AsyncSession, user_id) -> list[str]:
    sub = await UserChatbotSubscriptionRepository.get_active_subscription_by_user(db, user_id)
    if not sub or not sub.plan or not sub.plan.services:
        return ["*"]  # fallback to full access if unknown
    return [srv.name for srv in sub.plan.services]


async def _choose_chatbot(db: AsyncSession, user_id, page_id: str) -> str:
    # Decide which chatbot to use based on toggles
    cfg = None
    stmt = select(MessengerBotConfig).where(
        MessengerBotConfig.user_id == user_id,
        MessengerBotConfig.page_id == page_id,
    )
    res = await db.execute(stmt)
    cfg = res.scalars().first()

    # Defaults: mobile on, custom off
    mobile_on = True
    custom_on = False
    if cfg:
        mobile_on = bool(cfg.mobile_enabled)
        custom_on = bool(cfg.custom_enabled)

    if mobile_on and custom_on:
        return "mobile"  # default priority when both enabled
    if custom_on:
        return "custom"
    # else
    return "mobile"


async def _generate_reply(
    db: AsyncSession,
    user_id,
    page_id: str,
    psid: str,
    message_text: str,
) -> Optional[str]:
    chatbot = await _choose_chatbot(db, user_id, page_id)

    # Fetch user API key (prefer Gemini)
    # We only have a lightweight User; load full if needed
    # Use a direct query to get user api keys
    from app.models.user import User as UserModel
    user: UserModel = await db.get(UserModel, user_id)
    api_key_enc = user.gemini_api_key if user and user.gemini_api_key else user.openai_api_key if user else None
    if not api_key_enc:
        return None
    try:
        api_key = token_encryption.decrypt(api_key_enc)
    except Exception:
        return None

    customer_id = str(user_id)
    thread_id = psid  # use PSID as thread/session id

    if chatbot == "mobile":
        scopes = await _get_scopes_from_subscription(db, user_id)
        try:
            res = await ChatbotService.chat_with_bot(
                thread_id=thread_id,
                query=message_text,
                customer_id=customer_id,
                llm_provider="google_genai",
                api_key=api_key,
                scopes=scopes,
            )
            # ChatbotService returns dict from ChatbotMobileStore: {"response": "..."}
            return res.get("response") if isinstance(res, dict) else None
        except Exception:
            return None
    else:
        # custom (linh kiện)
        try:
            from app.configs.settings import settings as cfg
            url = f"{cfg.CHATBOT_CUSTOM_API_BASE_URL}/chat/{customer_id}"
            form_data = {
                "message": message_text,
                "model_choice": "gemini",
                "api_key": api_key,
                "session_id": thread_id,
            }
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, data=form_data)
                if resp.status_code != 200:
                    return None
                data = resp.json()
                # ChatbotCustom returns ChatResponse schema with 'reply'
                return data.get("reply") if isinstance(data, dict) else None
        except Exception:
            return None


async def _send_message_to_psid(page_access_token: str, psid: str, text: str) -> None:
    if not text:
        return
    url = f"{FACEBOOK_API_BASE_URL}/me/messages"
    payload = {
        "recipient": {"id": psid},
        "message": {"text": text},
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.post(url, params={"access_token": page_access_token}, json=payload)
        r.raise_for_status()


@router.get("/webhook")
async def verify_webhook(
    request: Request,
):
    mode = request.query_params.get("hub.mode")
    token = request.query_params.get("hub.verify_token")
    challenge = request.query_params.get("hub.challenge")

    if mode and token and mode == "subscribe" and token == VERIFY_TOKEN:
        # Return raw challenge as plain text per FB requirements
        ch = challenge or ""
        return PlainTextResponse(content=str(ch), status_code=200)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Verification failed")


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    raw = await request.body()
    sig = request.headers.get("x-hub-signature-256")
    if not _verify_signature(raw, sig):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid signature")

    try:
        body = json.loads(raw.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    if body.get("object") != "page":
        # Not a page subscription
        raise HTTPException(status_code=404, detail="Not a page subscription")

    # Process entries
    entries = body.get("entry", [])
    for entry in entries:
        page_id = str(entry.get("id")) if entry.get("id") else None
        messaging_events = entry.get("messaging", [])
        for event in messaging_events:
            try:
                sender_id = event.get("sender", {}).get("id")
                recipient_id = event.get("recipient", {}).get("id")
                timestamp_ms = event.get("timestamp")

                # Only process text messages from users (not echoes)
                message_obj = event.get("message")
                if not message_obj:
                    continue
                if message_obj.get("is_echo"):
                    # Store echo as outgoing for record and skip reply
                    user_obj, page_token, acc = await _get_user_and_page_token_by_page_id(db, recipient_id or page_id or "")
                    if user_obj:
                        # Avoid duplicate by mid
                        mid = message_obj.get("mid")
                        if mid:
                            from sqlalchemy import select as _select
                            existing = await db.execute(_select(MessengerMessage).where(MessengerMessage.message_mid == mid))
                            if existing.scalars().first():
                                continue
                        msg = MessengerMessage(
                            user_id=user_obj.id,
                            page_id=page_id,  # always store Page ID here
                            sender_id=sender_id,
                            recipient_id=recipient_id or page_id,
                            message_mid=mid,
                            message_text=message_obj.get("text"),
                            attachments=message_obj.get("attachments"),
                            timestamp_ms=timestamp_ms,
                            direction="out",
                            status="replied",
                        )
                        db.add(msg)
                        await db.commit()
                    continue

                text = message_obj.get("text")
                if not text:
                    # Optionally ignore non-text attachments for now
                    continue

                # Find user and page access token
                user_obj, page_token, acc = await _get_user_and_page_token_by_page_id(db, recipient_id or page_id or "")
                if not user_obj or not page_token:
                    # Cannot process without mapping or token; skip persisting to avoid orphaned records
                    continue

                # Save inbound message
                # Avoid duplicate inbound by mid
                mid = message_obj.get("mid")
                if mid:
                    from sqlalchemy import select as _select
                    existing_in = await db.execute(_select(MessengerMessage).where(MessengerMessage.message_mid == mid))
                    if existing_in.scalars().first():
                        continue

                inbound = MessengerMessage(
                    user_id=user_obj.id,
                    page_id=recipient_id or page_id,
                    sender_id=sender_id,
                    recipient_id=recipient_id or page_id,
                    message_mid=mid,
                    message_text=text,
                    attachments=message_obj.get("attachments"),
                    timestamp_ms=timestamp_ms,
                    direction="in",
                    status="received",
                )
                db.add(inbound)
                await db.commit()

                # Generate reply via chatbot
                reply = await _generate_reply(db, user_obj.id, recipient_id or page_id, sender_id, text)

                if reply:
                    # Send reply back to PSID
                    await _send_message_to_psid(page_token, sender_id, reply)
                    # Don't insert outbound here; rely on echo event to record official send

            except Exception as e:
                # Best-effort: do not block webhook on single event failure
                try:
                    if recipient_id or page_id:
                        # If we already have a record with the same mid, update it instead of inserting a duplicate
                        mid_existing = event.get("message", {}).get("mid") if event.get("message") else None
                        if mid_existing:
                            from sqlalchemy import select as _select
                            result = await db.execute(_select(MessengerMessage).where(MessengerMessage.message_mid == mid_existing))
                            existing_msg = result.scalars().first()
                            if existing_msg:
                                existing_msg.status = "error"
                                existing_msg.error = str(e)
                                await db.commit()
                                continue

                        fail = MessengerMessage(
                            user_id=user_obj.id if 'user_obj' in locals() and user_obj else None,
                            page_id=recipient_id or page_id,
                            sender_id=sender_id,
                            recipient_id=recipient_id or page_id,
                            message_mid=mid_existing,
                            message_text=event.get("message", {}).get("text") if event.get("message") else None,
                            attachments=event.get("message", {}).get("attachments") if event.get("message") else None,
                            timestamp_ms=event.get("timestamp"),
                            direction="in",
                            status="error",
                            error=str(e),
                        )
                        db.add(fail)
                        await db.commit()
                except Exception:
                    pass

    return {"status": "EVENT_RECEIVED"}


# ---------------- Bot config (toggle) endpoints ----------------
@router.get("/bot-config/{page_id}")
async def get_bot_config(
    page_id: str,
    current_user=Depends(check_active_subscription(required_max_social_accounts=1)),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(MessengerBotConfig).where(
        MessengerBotConfig.user_id == current_user.id,
        MessengerBotConfig.page_id == page_id,
    )
    res = await db.execute(stmt)
    cfg = res.scalars().first()
    if not cfg:
        return {"page_id": page_id, "mobile_enabled": True, "custom_enabled": False}
    return {
        "page_id": page_id,
        "mobile_enabled": bool(cfg.mobile_enabled),
        "custom_enabled": bool(cfg.custom_enabled),
    }


@router.put("/bot-config/{page_id}")
async def set_bot_config(
    page_id: str,
    payload: dict,
    current_user=Depends(check_active_subscription(required_max_social_accounts=1)),
    db: AsyncSession = Depends(get_db),
):
    mobile_enabled = payload.get("mobile_enabled")
    custom_enabled = payload.get("custom_enabled")
    if mobile_enabled is None and custom_enabled is None:
        raise HTTPException(status_code=400, detail="Cần cung cấp mobile_enabled hoặc custom_enabled")

    stmt = select(MessengerBotConfig).where(
        MessengerBotConfig.user_id == current_user.id,
        MessengerBotConfig.page_id == page_id,
    )
    res = await db.execute(stmt)
    cfg = res.scalars().first()

    if not cfg:
        cfg = MessengerBotConfig(
            user_id=current_user.id,
            page_id=page_id,
            mobile_enabled=bool(mobile_enabled) if mobile_enabled is not None else True,
            custom_enabled=bool(custom_enabled) if custom_enabled is not None else False,
        )
        db.add(cfg)
    else:
        if mobile_enabled is not None:
            cfg.mobile_enabled = bool(mobile_enabled)
        if custom_enabled is not None:
            cfg.custom_enabled = bool(custom_enabled)

    await db.commit()

    return {
        "page_id": page_id,
        "mobile_enabled": bool(cfg.mobile_enabled),
        "custom_enabled": bool(cfg.custom_enabled),
    }
