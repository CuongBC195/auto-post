import httpx
from typing import Optional
import aiofiles
import os
import tempfile
FACEBOOK_GRAPH_API_URL = "https://graph.facebook.com/v23.0"
import traceback
import asyncio

async def post_text_to_facebook_page(page_id: str, access_token: str, message: str) -> dict:
    """Posts a text message to a Facebook Page."""
    url = f"{FACEBOOK_GRAPH_API_URL}/{page_id}/feed"
    params = {
        'message': message,
        'access_token': access_token
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(url, params=params)
        response.raise_for_status()  # Raise an exception for bad status codes
        return response.json()

async def post_photo_to_facebook_page(page_id: str, access_token: str, image_url: str, caption: str = ""):
    """
    Tải ảnh từ URL và post lên Facebook Page
    """
    timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)

    async with httpx.AsyncClient(timeout=timeout_config) as client:
        # ✅ Tải ảnh qua async
        image_response = await client.get(image_url)
        image_response.raise_for_status()
        image_data = image_response.content

        files = {
            "source": ("filename.png", image_data, "image/png")
        }
        data = {
            "access_token": access_token,
            "caption": caption
        }

        # ✅ Gửi ảnh lên Facebook
        url = f"https://graph.facebook.com/v23.0/{page_id}/photos"
        response = await client.post(url, data=data, files=files)
        response.raise_for_status()
        return response.json()
# ---------------- New helper for multiple photos -----------------
async def post_multiple_photos_to_facebook_page(page_id: str, access_token: str, image_urls: list[str], caption: str = "") -> dict:
    """Đăng nhiều ảnh lên Page trong cùng một bài viết.

    Quy trình:
    1. Upload từng ảnh với published=false để lấy media_fbid
    2. Tạo post /feed với attached_media[*] tham chiếu tới các media_fbid trên
    """

    # Bước 1: upload từng ảnh, published=false
    media_fbids = []
    timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)
    async with httpx.AsyncClient(timeout=timeout_config) as client:
        for img_url in image_urls:
            # lấy binary ảnh
            try:
                img_bytes = (await client.get(img_url)).content
            except Exception:
                # Nếu không tải được, bỏ qua ảnh đó
                continue
            files = {
                "source": ("image.png", img_bytes, "image/png")
            }
            data = {
                "published": "false",
                "access_token": access_token,
            }
            upload_resp = await client.post(f"{FACEBOOK_GRAPH_API_URL}/{page_id}/photos", data=data, files=files)
            upload_resp.raise_for_status()
            media_id = upload_resp.json().get("id")
            if media_id:
                media_fbids.append(media_id)

        if not media_fbids:
            raise ValueError("Không upload được ảnh nào lên Facebook")

        # Bước 2: tạo bài viết feed với attached_media
        attach_payload = {}
        for idx, mid in enumerate(media_fbids):
            attach_payload[f"attached_media[{idx}]"] = f"{{\"media_fbid\":\"{mid}\"}}"

        data_feed = {
            "access_token": access_token,
            "message": caption or "",
            **attach_payload
        }
        feed_resp = await client.post(f"{FACEBOOK_GRAPH_API_URL}/{page_id}/feed", data=data_feed)
        feed_resp.raise_for_status()
        return feed_resp.json() | {"media_fbids": media_fbids}


async def post_video_to_facebook_page(page_id: str, access_token: str, video_url: str | list[str], description: Optional[str] = None) -> dict:
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".mp4")
    os.close(tmp_fd)

    try:
        # Bước 1: Tải video về
        async with httpx.AsyncClient() as client:
            # Nếu video_url là list, lấy phần tử đầu tiên
            video_src = video_url[0] if isinstance(video_url, list) else video_url
            video_response = await client.get(video_src)
            video_response.raise_for_status()

            async with aiofiles.open(tmp_path, "wb") as out_file:
                await out_file.write(video_response.content)

        # Bước 2: Đăng video lên Facebook
        url = f"{FACEBOOK_GRAPH_API_URL}/{page_id}/videos"
        data = {
            "access_token": access_token
        }
        if description:
            data["description"] = description

        async with aiofiles.open(tmp_path, "rb") as f:
            file_data = await f.read()

        files = {
            "source": ("video.mp4", file_data, "video/mp4")
        }
        timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            try:
                response = await client.post(url, data=data, files=files)
                response.raise_for_status()

                try:
                    return response.json()
                except Exception as json_err:
                    print("[Warning] Không thể parse JSON:", json_err)
                    print("[Raw response]:", response.text)
                    return {
                        "warning": "Video có thể đã được đăng, nhưng không đọc được JSON",
                        "raw_response": response.text
                    }

            except httpx.HTTPStatusError as e:
                status_code = e.response.status_code
                response_text = e.response.text
                print(f"[HTTPStatusError] Status code: {status_code}")
                print(f"[HTTPStatusError] Response text: {response_text}")

                return {
                    "error": f"HTTP {status_code}",
                    "details": response_text
                }

    except Exception as e:
        print(f"[Unexpected error] {e}")
        traceback.print_exc()  # in toàn bộ stack trace
        return {"error": "Unexpected error", "details": str(e)}

    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

async def post_reel_to_facebook_page(
    page_id: str,
    access_token: str,
    video_url: str,
    description: str = "",
    cover_url: str = None
) -> dict:
    """
    Đăng Facebook Reel lên Page sử dụng video_url (public), mô tả, và cover (nếu có).
    Chỉ trả về video_id và publish_data, không kiểm tra trạng thái video ở đây.
    """
    try:
        # Bước 1: Khởi tạo upload session
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"https://graph.facebook.com/v23.0/{page_id}/video_reels",
                json={
                    "upload_phase": "start",
                    "access_token": access_token
                }
            )
            resp.raise_for_status()
            data = resp.json()
            video_id = data["video_id"]
            upload_url = data["upload_url"]

        # Bước 2: Upload video từ URL (file_url)
        timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)
        async with httpx.AsyncClient(timeout=timeout_config) as client:
            resp = await client.post(
                upload_url,
                headers={
                    "Authorization": f"OAuth {access_token}",
                    "file_url": video_url
                }
            )
            resp.raise_for_status()
            upload_result = resp.json() if resp.content else {"success": True}

        # Bước 3: Hoàn tất và publish
        payload = {
            "upload_phase": "finish",
            "access_token": access_token,
            "video_id": video_id,
            "video_state": "PUBLISHED"
        }
        if description:
            payload["description"] = description
        if cover_url:
            payload["thumb"] = cover_url

        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"https://graph.facebook.com/v23.0/{page_id}/video_reels",
                json=payload
            )
            resp.raise_for_status()
            publish_data = resp.json()

        return {
            "video_id": video_id,
            "upload_result": upload_result,
            "publish_data": publish_data
        }
    except Exception as e:
        traceback.print_exc()
        return {"error": str(e)}

async def poll_facebook_video_status(
    video_id: str,
    access_token: str,
    interval: float = 10.0,
    max_attempts: int = 6
) -> dict:
    """
    Poll trạng thái video Facebook nhiều lần, trả về kết quả cuối cùng hoặc timeout.
    interval: số giây giữa các lần kiểm tra
    max_attempts: số lần kiểm tra tối đa
    """
    status_url = f"https://graph.facebook.com/v23.0/{video_id}?fields=status&access_token={access_token}"
    last_status = None
    for attempt in range(max_attempts):
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(status_url)
                resp.raise_for_status()
                status_data = resp.json()
                last_status = status_data
                video_status = status_data.get("status", {})
                # Nếu đã có lỗi hoặc đã published thì trả về luôn
                if isinstance(video_status, dict):
                    if video_status.get("video_status") == "error":
                        return {"final": True, "status_data": status_data}
                    if video_status.get("video_status") == "published":
                        return {"final": True, "status_data": status_data}
        except Exception as e:
            print(f"[poll_facebook_video_status] Lỗi khi kiểm tra trạng thái: {e}")
        if attempt < max_attempts - 1:
            await asyncio.sleep(interval)
    # Nếu hết số lần kiểm tra mà vẫn chưa có kết quả cuối cùng
    return {"final": False, "status_data": last_status}