import uuid
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.platform_post import PlatformPost
from app.models.social_account import SocialAccount
# from app.models.post import Post
from app.models.media_asset import MediaAsset
# from app.models.post_media import PostMedia
from app.utils.crypto import token_encryption
import httpx
import asyncio
import json
from fastapi import HTTPException

INSTAGRAM_GRAPH_API_URL = "https://graph.facebook.com/v23.0"

class InstagramService:
    @staticmethod
    def _extract_urls(url_field):
        """
        Trả về danh sách URL từ trường url của MediaAsset.
        - Nếu đã là list, trả về nguyên vẹn.
        - Nếu là chuỗi JSON của list, parse rồi trả về.
        - Ngược lại, trả về list chứa chính chuỗi đó.
        """
        if url_field is None:
            return []
        # Nếu đã là list (được ORM cast thành list) -> trả về ngay
        if isinstance(url_field, list):
            return url_field
        # Thử parse JSON list
        try:
            parsed = json.loads(url_field)
            if isinstance(parsed, list):
                return parsed
        except Exception:
            pass
        # Mặc định coi là một URL đơn
        return [url_field]

    @staticmethod
    async def publish_platform_post(
        db: AsyncSession,
        platform_post_id: uuid.UUID
    ) -> dict:
        # 1. Lấy thông tin platform_post
        stmt_pp = select(PlatformPost).where(PlatformPost.id == platform_post_id)
        result_pp = await db.execute(stmt_pp)
        platform_post: PlatformPost = result_pp.scalars().first()
        if not platform_post:
            raise Exception("Không tìm thấy bản ghi platform_post.")
        # 2. Lấy thông tin post gốc
        stmt_post = select(Post).where(Post.id == platform_post.post_id)
        result_post = await db.execute(stmt_post)
        post: Post = result_post.scalars().first()
        if not post:
            raise Exception("Không tìm thấy bài đăng (post) trong hệ thống.")
        # 3. Lấy thông tin social_account
        stmt_acc = select(SocialAccount).where(SocialAccount.id == platform_post.social_account_id)
        result_acc = await db.execute(stmt_acc)
        social_account: SocialAccount = result_acc.scalars().first()
        if not social_account or social_account.platform != "instagram":
            raise Exception("Không tìm thấy tài khoản Instagram hợp lệ.")
        # 4. Giải mã access_token và lấy IG_USER_ID
        access_token = token_encryption.decrypt(social_account.access_token)
        ig_user_id = social_account.account_id
        # 5. Lấy media liên quan (nếu có)
        stmt_media = select(PostMedia, MediaAsset).join(MediaAsset, PostMedia.media_id == MediaAsset.id).where(PostMedia.post_id == post.id)
        result_media = await db.execute(stmt_media)
        media_list = result_media.all()
        image_urls = []
        video_urls = []
        for pm, media in media_list:
            urls = InstagramService._extract_urls(media.url)
            if pm.media_type == "image":
                image_urls.extend(urls)
            if pm.media_type == "video":
                video_urls.extend(urls)
        # 6. Lấy định dạng post đặc thù từ platform_specific_data
        platform_specific_data = platform_post.platform_specific_data or {}
        media_type = platform_specific_data.get("instagram_media_type", "PHOTO")  # IMAGE, VIDEO, REELS, CAROUSEL
        # Nếu chưa chọn CAROUSEL nhưng có nhiều media, tự động chuyển
        if media_type != "CAROUSEL" and (len(image_urls) + len(video_urls) > 1):
            media_type = "CAROUSEL"
        caption = post.content or ""
        # 7. Đăng bài lên Instagram
        timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            try:
                if media_type == "CAROUSEL":
                    # Tạo từng media container (is_carousel_item=true)
                    children_ids = []
                    for url in image_urls + video_urls:
                        is_video = url in video_urls
                        create_media_payload = {
                            "access_token": access_token,
                            "caption": caption if not children_ids else "",  # chỉ caption cho ảnh đầu
                            "is_carousel_item": True
                        }
                        if is_video:
                            create_media_payload["media_type"] = "VIDEO"
                            create_media_payload["video_url"] = url
                        else:
                            create_media_payload["media_type"] = "IMAGE"
                            create_media_payload["image_url"] = url
                        resp = await client.post(f"{INSTAGRAM_GRAPH_API_URL}/{ig_user_id}/media", json=create_media_payload)
                        resp.raise_for_status()
                        children_ids.append(resp.json()["id"])
                    # Tạo carousel container
                    carousel_payload = {
                        "access_token": access_token,
                        "media_type": "CAROUSEL",
                        "children": ",".join(children_ids),
                        "caption": caption
                    }
                    resp = await client.post(f"{INSTAGRAM_GRAPH_API_URL}/{ig_user_id}/media", json=carousel_payload)
                    resp.raise_for_status()
                    container_id = resp.json()["id"]
                else:
                    # Đăng ảnh, video, reels đơn lẻ
                    create_media_payload = {
                        "access_token": access_token,
                        "caption": caption
                    }
                    if media_type == "PHOTO":
                        create_media_payload["image_url"] = image_urls[0]
                        create_media_payload["media_type"] = "PHOTO"
                    elif media_type == "VIDEO":
                        # Instagram không còn hỗ trợ VIDEO, tự động chuyển sang REELS
                        create_media_payload["video_url"] = video_urls[0]
                        create_media_payload["media_type"] = "REELS"
                    elif media_type == "REELS":
                        create_media_payload["video_url"] = video_urls[0]
                        create_media_payload["media_type"] = "REELS"
                    else:
                        raise Exception("media_type không hợp lệ cho Instagram")
                    resp = await client.post(f"{INSTAGRAM_GRAPH_API_URL}/{ig_user_id}/media", json=create_media_payload)
                    resp.raise_for_status()
                    container_id = resp.json()["id"]
                    # Nếu là REELS, chờ 30s trước khi publish
                    if create_media_payload["media_type"] == "REELS":
                        await asyncio.sleep(30)
                # Publish container
                publish_payload = {
                    "access_token": access_token,
                    "creation_id": container_id
                }
                resp = await client.post(f"{INSTAGRAM_GRAPH_API_URL}/{ig_user_id}/media_publish", json=publish_payload)
                resp.raise_for_status()
                media_id = resp.json()["id"]
                # Poll trạng thái
                status_code = None
                for _ in range(10):
                    await asyncio.sleep(6)
                    status_resp = await client.get(f"{INSTAGRAM_GRAPH_API_URL}/{container_id}?fields=status_code&access_token={access_token}")
                    status_resp.raise_for_status()
                    status_code = status_resp.json().get("status_code")
                    if status_code in ("PUBLISHED", "ERROR", "FINISHED", "EXPIRED"):
                        break
                # Lấy permalink nếu đã publish thành công
                permalink = None
                if status_code == "PUBLISHED":
                    try:
                        permalink_resp = await client.get(f"{INSTAGRAM_GRAPH_API_URL}/{media_id}?fields=permalink&access_token={access_token}")
                        permalink_resp.raise_for_status()
                        permalink = permalink_resp.json().get("permalink")
                    except Exception:
                        permalink = None
                # Cập nhật DB
                platform_post.platform_post_id = media_id
                platform_post.status = "published" if status_code == "PUBLISHED" else "failed"
                platform_post.post_url = permalink if status_code == "PUBLISHED" else None
                platform_post.platform_specific_data = platform_post.platform_specific_data or {}
                platform_post.platform_specific_data["status_code"] = status_code
                if permalink:
                    platform_post.platform_specific_data["permalink"] = permalink
                platform_post.published_at = datetime.utcnow() if status_code == "PUBLISHED" else None
                platform_post.updated_at = datetime.utcnow()
                await db.commit()
                await db.refresh(platform_post)
                return {
                    "media_id": media_id,
                    "status_code": status_code,
                    "post_url": permalink
                }
            except Exception as e:
                # Nếu là lỗi HTTP từ httpx, lấy response content nếu có
                error_response = None
                error_json = None
                if isinstance(e, httpx.HTTPStatusError) and hasattr(e, 'response'):
                    try:
                        error_response = e.response.text
                        import json
                        try:
                            error_json = json.loads(error_response)
                        except Exception:
                            error_json = None
                    except Exception:
                        error_response = str(e)
                platform_post.status = "failed"
                platform_post.platform_specific_data = platform_post.platform_specific_data or {}
                platform_post.platform_specific_data["error"] = str(e)
                if error_response:
                    platform_post.platform_specific_data["error_response"] = error_response
                if error_json:
                    platform_post.platform_specific_data["error_json"] = error_json
                platform_post.updated_at = datetime.utcnow()
                await db.commit()
                await db.refresh(platform_post)
                # Trả về lỗi chi tiết cho API
                if error_json:
                    raise HTTPException(status_code=400, detail=error_json)
                elif error_response:
                    raise HTTPException(status_code=400, detail=error_response)
                else:
                    raise HTTPException(status_code=400, detail=str(e)) 