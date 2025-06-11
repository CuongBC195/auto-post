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
    # Tải ảnh về từ Supabase
    image_data = httpx.get(image_url).content

    files = {
        "source": ("filename.png", image_data, "image/png")
    }
    data = {
        "access_token": access_token,
        "caption": caption
    }

    url = f"https://graph.facebook.com/v23.0/{page_id}/photos"
    timeout_config = httpx.Timeout(60.0, connect=10.0, read=50.0, write=50.0)
    async with httpx.AsyncClient(timeout=timeout_config) as client:
        response = await client.post(url, data=data, files=files)
        response.raise_for_status()
        return response.json()

    


async def post_video_to_facebook_page(page_id: str, access_token: str, video_url: str, description: Optional[str] = None) -> dict:
    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".mp4")
    os.close(tmp_fd)

    try:
        # Bước 1: Tải video về
        async with httpx.AsyncClient() as client:
            video_response = await client.get(video_url)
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