from fastapi import APIRouter, Depends, HTTPException, status, Request, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
import httpx
import json
import asyncio
from typing import AsyncGenerator, Optional
import uuid
from app.database.database import get_db
from app.middlewares.auth_middleware import get_current_user
from app.middlewares.api_key_middleware import validate_api_key, api_key_header
from app.models.user import User
from app.configs.settings import settings
from app.logging.decorators import with_log_context
from app.models.user_zalo_session import UserZaloSession
from sqlalchemy import select, delete
import asyncio 

router = APIRouter()

# URL của zaloapi service
ZALO_API_BASE_URL = settings.ZALO_API_BASE_URL  # Base URL cho zaloapi service

async def get_zalo_session_key(
    db: AsyncSession, 
    user_id: str, 
    account_id: str | None = None
) -> str:
    """
    Hàm tiện ích để lấy session_key hợp lệ từ Database.
    - Logic: Tìm theo account_id nếu có, hoặc lấy session đầu tiên của user.
    - Trả về: ID của bản ghi trong DB (được ép kiểu string) -> Đây chính là chìa khóa gọi Node.js.
    """
    stmt = select(UserZaloSession).where(UserZaloSession.user_id == str(user_id))
    
    if account_id and str(account_id).strip():
        # Nếu có chỉ định account cụ thể
        stmt = stmt.where(UserZaloSession.zalo_id == str(account_id))
    else:
        # Nếu không, lấy cái đầu tiên tìm thấy
        stmt = stmt.limit(1)

    result = await db.execute(stmt)
    session = result.scalars().first()

    if not session:
        # Tùy business logic, có thể return None hoặc raise lỗi luôn
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Không tìm thấy phiên kết nối Zalo hợp lệ."
        )
    
    # [QUAN TRỌNG]: Trả về ID bản ghi làm session_key
    return str(session.id)

@router.get("/login-qr")
@with_log_context(
    event_action="zalo.login_qr_stream",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def login_qr_stream(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Login hỗ trợ Multi-account & Kick user cũ
    Sử dụng ID bản ghi làm session_key (Không sửa DB).
    """
    user = current_user
    temp_display_name = "Zalo User"
    
    # 1. TẠO SESSION "GIỮ CHỖ" TRONG DB ĐỂ LẤY ID
    # Zalo ID tạm thời là UUID để tránh lỗi trùng lặp Unique Constraint
    temp_zalo_uid = f"pending_{uuid.uuid4()}"
    
    pending_session = UserZaloSession(
        user_id=str(user.id),
        zalo_id=temp_zalo_uid,
        display_name="Đang quét mã..."
    )
    db.add(pending_session)
    await db.commit()
    await db.refresh(pending_session)
    
    # Lấy ID này làm KEY cho phiên làm việc
    # Ví dụ: current_session_id = 105
    current_session_id = pending_session.id
    unique_session_key = str(current_session_id)

    # --- HÀM VALIDATE & SAVE ---
    async def validate_and_save_session(real_zalo_uid: str, display_name: str):
        real_zalo_uid = str(real_zalo_uid)
        
        # 1. TÌM XUNG ĐỘT (LOGIC ĐÁ USER CŨ)
        # Tìm xem Zalo ID thật này đã tồn tại ở bản ghi nào khác chưa
        stmt = select(UserZaloSession).where(UserZaloSession.zalo_id == real_zalo_uid)
        result = await db.execute(stmt)
        old_session = result.scalars().first()

        try:
            # Nếu tìm thấy session cũ (của user A hoặc chính user này cũ)
            if old_session:
                # Nếu không phải là cái chúng ta đang tạo (đề phòng trùng hợp)
                if old_session.id != current_session_id:
                    # Gọi API Logout session cũ bên Node để dọn dẹp (Optional)
                    try:
                        async with httpx.AsyncClient(timeout=5.0) as client:
                            await client.post(
                                f"{ZALO_API_BASE_URL}/api/auth/logout",
                                json={"key": str(old_session.id)}
                            )
                    except: pass

                    # XÓA BẢN GHI CŨ -> User cũ sẽ bị đá
                    await db.delete(old_session)
                    # Flush để DB nhận biết dòng cũ đã mất, nhường chỗ cho Unique Constraint
                    await db.flush() 

            # 2. CẬP NHẬT SESSION HIỆN TẠI (TỪ TEMP -> REAL)
            # Lấy lại session đang pending
            current_sess = await db.get(UserZaloSession, current_session_id)
            if current_sess:
                current_sess.zalo_id = real_zalo_uid
                current_sess.display_name = display_name
                current_sess.user_id = str(user.id) # Gán chủ sở hữu mới (nếu cần)
            
            await db.commit()
            return True, None
            
        except Exception as e:
            await db.rollback()
            return False, f"Lỗi database: {str(e)}"

    # --- STREAM GENERATOR ---
    async def event_stream() -> AsyncGenerator[str, None]:
        nonlocal temp_display_name

        async with httpx.AsyncClient(timeout=300.0) as client:
            # Dùng ID (50, 51...) làm key
            params = {"key": unique_session_key}
            url = f"{ZALO_API_BASE_URL}/api/auth/qr"
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}

            try:
                async with client.stream("GET", url, params=params, headers=headers) as response:
                    if response.status_code != 200:
                        err = {"type": "error", "error": f"Lỗi ZaloAPI: {response.status_code}"}
                        yield f"data: {json.dumps(err)}\n\n"
                        return

                    async for chunk in response.aiter_text():
                        if chunk.strip() and "data:" in chunk:
                            try:
                                raw_json = chunk.replace("data: ", "").strip()
                                event_data = json.loads(raw_json)
                                event_type = event_data.get("type")

                                if event_type == "QRCodeScanned":
                                    data_content = event_data.get("data", {})
                                    if "display_name" in data_content:
                                        temp_display_name = data_content["display_name"]
                                
                                elif event_type == "SessionSaved":
                                    zalo_uid = event_data.get("uid")
                                    if zalo_uid:
                                        # Gọi hàm xử lý DB
                                        is_valid, error_msg = await validate_and_save_session(zalo_uid, temp_display_name)
                                        
                                        if not is_valid:
                                            # Nếu lỗi DB -> Logout ngay cái session tạm vừa tạo
                                            try:
                                                async with httpx.AsyncClient() as logout_client:
                                                    await logout_client.post(
                                                        f"{ZALO_API_BASE_URL}/api/auth/logout",
                                                        json={"key": unique_session_key}
                                                    )
                                                # Xóa dòng rác trong DB
                                                stmt_del = delete(UserZaloSession).where(UserZaloSession.id == current_session_id)
                                                await db.execute(stmt_del)
                                                await db.commit()
                                            except: pass
                                            
                                            err_response = {"type": "error", "error": error_msg}
                                            yield f"data: {json.dumps(err_response)}\n\n"
                                            return

                            except json.JSONDecodeError: pass
                            except Exception as e: print(f"Logic Error: {e}")

                        yield chunk
            except Exception as e:
                # Nếu client ngắt kết nối giữa chừng (đóng tab) -> Dọn dẹp dòng pending rác
                # (Chỉ dọn nếu nó vẫn còn là pending_...)
                try:
                    chk_stmt = select(UserZaloSession).where(
                        UserZaloSession.id == current_session_id,
                        UserZaloSession.zalo_id.like("pending_%")
                    )
                    res = await db.execute(chk_stmt)
                    if res.scalars().first():
                        await db.delete(res.scalars().first())
                        await db.commit()
                except: pass
                raise e

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
        }
    )
@router.get("/status")
@with_log_context(
    event_action="zalo.status.get",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)

@router.get("/status")
@with_log_context(
    event_action="zalo.status.get",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_zalo_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    account_id: str | None = None
):
    """
    - Nếu có account_id: Trả về { "ok": bool, "status": ... } của 1 account.
    - Nếu KHÔNG có account_id: Trả về danh sách trạng thái của TẤT CẢ account user đang có.
    """
    try:
        user = current_user

        # --- CASE 1: KIỂM TRA 1 TÀI KHOẢN CỤ THỂ ---
        if account_id:
            try:
                session_key = await get_zalo_session_key(db, str(user.id), account_id)
            except HTTPException as e:
                if e.status_code == 404:
                    return {"ok": False, "exists": False, "message": "Account not found in DB"}
                raise e

            async with httpx.AsyncClient(timeout=10.0) as client:
                url = f"{ZALO_API_BASE_URL}/api/auth/session/{session_key}"
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        return resp.json()
                    return {"ok": False, "exists": False, "error": "Node service error"}
                except Exception as e:
                    return {"ok": False, "exists": False, "error": str(e)}

        # --- CASE 2: KIỂM TRA TẤT CẢ TÀI KHOẢN (BULK CHECK) ---
        else:
            # 1. Lấy tất cả session của user từ DB
            stmt = select(UserZaloSession).where(UserZaloSession.user_id == str(user.id))
            result = await db.execute(stmt)
            sessions = result.scalars().all()

            if not sessions:
                return {"items": []}

            # 2. Định nghĩa hàm check nhỏ để chạy song song
            async def check_single_session(client, sess):
                # Dùng ID bản ghi làm key (theo logic không sửa DB)
                key = str(sess.id) 
                url = f"{ZALO_API_BASE_URL}/api/auth/session/{key}"
                try:
                    resp = await client.get(url)
                    data = resp.json() if resp.status_code == 200 else {"ok": False}
                    
                    # Trả về data kèm thông tin định danh để frontend dễ map
                    return {
                        "account_id": sess.zalo_id,
                        "display_name": sess.display_name,
                        "session_key": key,
                        "status": data, # Kết quả từ Node
                        "is_alive": data.get("ok", False) and str(data.get("exists", "")).lower() == "true"
                    }
                except Exception:
                    return {
                        "account_id": sess.zalo_id,
                        "display_name": sess.display_name,
                        "session_key": key,
                        "is_alive": False,
                        "error": "Timeout/Error"
                    }

            # 3. Chạy song song tất cả request bằng asyncio.gather
            # Dùng 1 client duy nhất để tận dụng Connection Pooling
            async with httpx.AsyncClient(timeout=8.0) as client:
                tasks = [check_single_session(client, sess) for sess in sessions]
                results = await asyncio.gather(*tasks)

            return {"items": results}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
@router.get("/sessions")
@with_log_context(
    event_action="zalo.sessions.list",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def list_zalo_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Liệt kê các tài khoản Zalo từ Database của user hiện tại.
    """
    try:
        user = current_user
        
        # 1. Truy vấn DB: Lấy tất cả bản ghi thuộc về user này
        stmt = select(UserZaloSession).where(UserZaloSession.user_id == str(user.id))
        result = await db.execute(stmt)
        sessions = result.scalars().all()

        # 2. Format dữ liệu trả về cho Frontend
        items = []
        for sess in sessions:
            items.append({
                "account_id": sess.zalo_id,      # Zalo UID
                "display_name": sess.display_name, # Tên hiển thị
                "session_key": str(sess.id),     # Key để gọi API (ID bản ghi)
                "created_at": sess.created_at.isoformat() if sess.created_at else None
            })

        return {"items": items}

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi liệt kê phiên: {str(e)}"
        )
@router.post("/send-image-file")
@with_log_context(
    event_action="zalo.send_image_file",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def send_zalo_image_file(
    request: Request,
    thread_id: str = Form(...),
    message: str | None = Form(None),
    account_id: str | None = Form(None),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Gửi ảnh từ tệp người dùng tải lên (multipart/form-data) tới một thread Zalo thông qua service zaloapi.

    Form fields: thread_id (required), message (optional), image (file field)
    Forward đến zaloapi: POST /api/groups/send-image-file (multipart)
    """
    try:
        if not thread_id or not str(thread_id).strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing thread_id")
        if not image:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing image file")

        user = current_user
        session_key = await get_zalo_session_key(db, str(user.id), account_id)
        url = f"{ZALO_API_BASE_URL}/api/groups/send-image-file"

        file_bytes = await image.read()
        files = {
            "image": (image.filename or "image.jpg", file_bytes, image.content_type or "application/octet-stream")
        }
        data = {
            "session_key": session_key,
            "thread_id": str(thread_id),
        }
        if message and str(message).strip():
            data["message"] = str(message)
        if account_id and str(account_id).strip():
            data["account_id"] = str(account_id)

        async with httpx.AsyncClient(timeout=120.0) as client:
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}
            response = await client.post(url, data=data, files=files, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                try:
                    err = response.json()
                except Exception:
                    err = {"detail": f"zaloapi error HTTP {response.status_code}"}
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=err.get("error") or err.get("detail") or "Không thể gửi ảnh (file)")
    except HTTPException:
        raise
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi gửi ảnh (file): {str(e)}",
        )

@router.post("/send-message")
@with_log_context(
    event_action="zalo.send_message",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def send_zalo_message(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Gửi tin nhắn văn bản tới một thread Zalo thông qua service zaloapi.

    Body JSON: { "thread_id": string, "message": string, "quote"?: object, "account_id"?: string }
    - Xác thực: Bearer JWT (user), và X-API-Key (đính kèm nếu có) để service node có thể kiểm tra quyền.
    - Chuyển tiếp tới zaloapi: POST /api/groups/send-message với payload { session_key, thread_id, message, quote? }.
    - quote: Đối tượng tin nhắn cần trích dẫn (đầy đủ các trường của tin nhắn gốc).
    """
    try:
        body = await request.json()
        thread_id = body.get("thread_id")
        message = body.get("message")
        account_id = body.get("account_id")
        quote = body.get("quote")
        if not thread_id or not str(thread_id).strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing thread_id")
        if not message or not str(message).strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing message")

        user = current_user
        real_session_key = None
        if account_id:
            # 1. Nếu có account_id, tìm ID bản ghi trong DB tương ứng
            stmt = select(UserZaloSession).where(
                UserZaloSession.user_id == str(user.id),
                UserZaloSession.zalo_id == str(account_id)
            )
            result = await db.execute(stmt)
            session_record = result.scalars().first()
            if session_record:
                # Dùng ID bản ghi làm Session Key (theo logic "Không sửa DB")
                real_session_key = str(session_record.id)
        
        if not real_session_key:
             raise HTTPException(status_code=400, detail="Không tìm thấy phiên đăng nhập Zalo nào hợp lệ.")
        url = f"{ZALO_API_BASE_URL}/api/groups/send-message"

        async with httpx.AsyncClient(timeout=30.0) as client:
            # Forward X-API-Key if present
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}
            payload = {"session_key": real_session_key, "thread_id": str(thread_id), "message": str(message)}
            if account_id and str(account_id).strip():
                payload["account_id"] = str(account_id)
            if quote is not None:
                payload["quote"] = quote
            response = await client.post(url, json=payload, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                # Try parse error body
                try:
                    err = response.json()
                except Exception:
                    err = {"detail": f"zaloapi error HTTP {response.status_code}"}
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=err.get("error") or err.get("detail") or "Không thể gửi tin nhắn")
    except HTTPException:
        raise
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi gửi tin nhắn: {str(e)}",
        )

@router.post("/send-image")
@with_log_context(
    event_action="zalo.send_image",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def send_zalo_image(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Gửi ảnh tới một thread Zalo thông qua service zaloapi.

    Body JSON: { "thread_id": string, "image_url"?: string, "file_path"?: string, "message"?: string }
    - Xác thực: Bearer JWT (user), và X-API-Key (đính kèm nếu có).
    - Chuyển tiếp tới zaloapi: POST /api/groups/send-image với payload { session_key, thread_id, image_url?, file_path?, message? }.
    """
    try:
        body = await request.json()
        thread_id = body.get("thread_id")
        image_url = body.get("image_url")
        file_path = body.get("file_path")
        message = body.get("message")
        account_id = body.get("account_id")

        if not thread_id or not str(thread_id).strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing thread_id")
        if (not image_url or not str(image_url).strip()) and (not file_path or not str(file_path).strip()):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing image_url or file_path")
        if not account_id or not str(account_id).strip():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Không có thông tin tài khoản!")
        user = current_user
        session_key = await get_zalo_session_key(db, str(user.id), account_id)
        url = f"{ZALO_API_BASE_URL}/api/groups/send-image"

        async with httpx.AsyncClient(timeout=60.0) as client:
            # Forward X-API-Key if present
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}
            payload = {
                "session_key": session_key,
                "thread_id": str(thread_id),
                **({"image_url": str(image_url)} if image_url else {}),
                **({"file_path": str(file_path)} if file_path else {}),
                **({"message": str(message)} if message else {}),
                **({"account_id": str(account_id)} if account_id else {}),
            }
            response = await client.post(url, json=payload, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                try:
                    err = response.json()
                except Exception:
                    err = {"detail": f"zaloapi error HTTP {response.status_code}"}
                raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=err.get("error") or err.get("detail") or "Không thể gửi ảnh")
    except HTTPException:
        raise
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service",
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi gửi ảnh: {str(e)}",
        )
@router.get("/conversations")
@with_log_context(
    event_action="zalo.conversations.list_v1",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_zalo_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    account_id: str | None = None,
):
    try:
        user = current_user
        session_id_key = None

        if account_id:
            # 1. Tìm bản ghi có account_id này
            stmt = select(UserZaloSession).where(
                UserZaloSession.user_id == str(user.id),
                UserZaloSession.zalo_id == str(account_id)
            )
            result = await db.execute(stmt)
            session = result.scalars().first()
            if session:
                # Lấy ID của bản ghi làm KEY
                session_id_key = str(session.id)
        else:
            # Lấy mặc định cái đầu tiên
            stmt = select(UserZaloSession).where(UserZaloSession.user_id == str(user.id)).limit(1)
            result = await db.execute(stmt)
            session = result.scalars().first()
            if session:
                session_id_key = str(session.id)

        if not session_id_key:
             return {"data": [], "items": []}

        async with httpx.AsyncClient(timeout=30.0) as client:
            url = f"{ZALO_API_BASE_URL}/api/messages/threads/{session_id_key}"
            response = await client.get(url)
            return response.json()

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
@router.get("/messages")
@with_log_context(
    event_action="zalo.messages.list_v1",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_zalo_messages(
    thread_id: str = None,
    peer_id: str = None,
    limit: int = 50,
    order: str = "desc",
    account_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy tin nhắn từ một cuộc trò chuyện Zalo cụ thể.
    
    - **thread_id**: ID của thread (cho nhóm)
    - **peer_id**: ID của peer (cho chat 1-1)
    - **limit**: Số lượng tin nhắn tối đa (mặc định 50)
    - **order**: Thứ tự sắp xếp (asc/desc, mặc định desc)
    """
    if not thread_id and not peer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cần cung cấp thread_id hoặc peer_id"
        )
    
    try:
        user = current_user
        async with httpx.AsyncClient(timeout=30.0) as client:
            session_key = await get_zalo_session_key(db, str(user.id), account_id)
            url = f"{ZALO_API_BASE_URL}/api/messages/conversation/{session_key}"
            
            params = {
                "limit": min(max(limit, 1), 200),
                "order": order if order in ["asc", "desc"] else "desc"
            }
            
            if thread_id:
                params["thread_id"] = thread_id
            if peer_id:
                params["peer_id"] = peer_id
            if account_id and str(account_id).strip():
                params["account_id"] = str(account_id)

            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy tin nhắn"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy tin nhắn: {str(e)}"
        )

@router.delete("/logout")
@with_log_context(
    event_action="zalo.logout",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
@router.delete("/logout")
@with_log_context(
    event_action="zalo.logout",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def logout_zalo(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    account_id: str | None = None, # Frontend gửi ID muốn logout
):
    """
    Đăng xuất khỏi Zalo.
    - Nếu có account_id: Đăng xuất tài khoản đó.
    - Nếu KHÔNG có account_id: Đăng xuất TẤT CẢ tài khoản của user này.
    """
    try:
        user = current_user
        
        # 1. TÌM CÁC SESSION CẦN XÓA
        stmt = select(UserZaloSession).where(UserZaloSession.user_id == str(user.id))
        
        if account_id and str(account_id).strip():
            # Nếu chỉ định rõ tài khoản nào -> Chỉ tìm tài khoản đó
            stmt = stmt.where(UserZaloSession.zalo_id == str(account_id))
            
        result = await db.execute(stmt)
        sessions_to_logout = result.scalars().all()

        if not sessions_to_logout:
            return {"message": "Không tìm thấy phiên đăng nhập nào để đăng xuất."}

        # 2. GỌI SANG NODE.JS ĐỂ ĐÓNG BROWSER (CLEANUP)
        # Chúng ta cố gắng logout bên Node trước, nhưng dù thành công hay thất bại
        # thì vẫn phải xóa trong DB để đảm bảo user không thấy nó nữa.
        async with httpx.AsyncClient(timeout=5.0) as client:
            for sess in sessions_to_logout:
                try:
                    # Dùng ID bản ghi làm key
                    real_key = str(sess.id) 
                    
                    await client.post(
                        f"{ZALO_API_BASE_URL}/api/auth/logout",
                        json={"key": real_key}
                    )
                except Exception as e:
                    print(f"Lỗi khi gọi Node logout key {real_key}: {e}")
                    # Tiếp tục chạy để xóa DB, không raise lỗi ở đây

        # 3. XÓA DỮ LIỆU TRONG DB
        # Lấy danh sách ID cần xóa
        ids_to_delete = [s.id for s in sessions_to_logout]
        
        delete_stmt = delete(UserZaloSession).where(UserZaloSession.id.in_(ids_to_delete))
        await db.execute(delete_stmt)
        await db.commit()

        return {"message": f"Đã đăng xuất {len(ids_to_delete)} tài khoản thành công"}

    except Exception as e:
        await db.rollback() # Rollback nếu lỗi DB
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi hệ thống khi đăng xuất: {str(e)}"
        )

@router.get("/conversations")
@with_log_context(
    event_action="zalo.conversations.list_v2",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    account_id: str | None = None,
):
    """
    Lấy danh sách cuộc trò chuyện Zalo của user.
    """
    try:
        user = current_user
        async with httpx.AsyncClient(timeout=10.0) as client:
            session_key = await get_zalo_session_key(db, str(user.id), account_id)
            url = f"{ZALO_API_BASE_URL}/api/messages/threads/{session_key}"
            
            response = await client.get(url)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy danh sách cuộc trò chuyện"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy cuộc trò chuyện: {str(e)}"
        )

@router.get("/messages")
@with_log_context(
    event_action="zalo.messages.list_v2",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_messages(
    thread_id: str = None,
    peer_id: str = None,
    limit: int = 50,
    order: str = "asc",
    account_id: str | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy tin nhắn trong cuộc trò chuyện.
    """
    try:
        user = current_user
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Sử dụng user_id làm session_key
            session_key = await get_zalo_session_key(db, str(user.id), account_id)
            
            params = {
                "limit": limit,
                "order": order
            }
            
            if thread_id:
                params["thread_id"] = thread_id
            if peer_id:
                params["peer_id"] = peer_id
                
            url = f"{ZALO_API_BASE_URL}/api/messages/conversation/{session_key}"
            if account_id and str(account_id).strip():
                params["account_id"] = str(account_id)
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy tin nhắn"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy tin nhắn: {str(e)}"
        )

@router.put("/chatbot-priority")
@with_log_context(
    event_action="zalo.chatbot_priority.set",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def set_chatbot_priority(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Đặt ưu tiên chatbot cho session của user.
    
    - **priority**: 'mobile' hoặc 'custom'
    """
    body = await request.json()
    priority = body.get("priority")
    # Cho phép xóa ưu tiên bằng cách gửi 'null' (string) hoặc null
    if isinstance(priority, str) and priority.lower() == "null":
        priority = None
    # Chỉ validate khi priority không phải None
    if priority is not None and priority not in ['mobile', 'custom']:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Priority phải là 'mobile' hoặc 'custom'"
        )
    
    try:
        user = current_user
        async with httpx.AsyncClient(timeout=10.0) as client:
            account_id = body.get("account_id")
            session_key = await get_zalo_session_key(db, str(user.id), account_id)
            url = f"{ZALO_API_BASE_URL}/api/session/{session_key}/chatbot-priority"
            
            payload = {"priority": priority}
            if account_id and str(account_id).strip():
                payload["account_id"] = str(account_id)
            response = await client.put(url, json=payload)
            
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể cập nhật ưu tiên chatbot"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi cập nhật ưu tiên chatbot: {str(e)}"
        )

@router.get("/chatbot-priority")
@with_log_context(
    event_action="zalo.chatbot_priority.get",
    event_category="zalo",
    source_layer="controller",
    source_controller="zalo_controller",
)
async def get_chatbot_priority(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    account_id: str | None = None,
):
    """
    Lấy thông tin ưu tiên chatbot của session hiện tại.
    """
    try:
        user = current_user
        async with httpx.AsyncClient(timeout=10.0) as client:
            session_key = await get_zalo_session_key(db, str(user.id), account_id)
            url = f"{ZALO_API_BASE_URL}/api/session/{session_key}/chatbot-priority"
            params = {}
            if account_id and str(account_id).strip():
                params["account_id"] = str(account_id)
            response = await client.get(url, params=params)
            
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                # Nếu session không tồn tại, trả về priority mặc định
                return {
                    "ok": True,
                    "chatbot_priority": "mobile"
                }
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Không thể lấy thông tin ưu tiên chatbot"
                )
                
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy ưu tiên chatbot: {str(e)}"
        )

@router.get("/bot-configs/me")
async def get_my_bot_config(
    request: Request,
    current_user: User = Depends(get_current_user), # Dùng get_current_user thay vì validate_api_key
    account_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy bot config của user hiện tại (session_key = user.id) từ zaloapi
    """
    try:
        user = current_user
        session_key = await get_zalo_session_key(db, str(user.id), account_id)
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            url = f"{ZALO_API_BASE_URL}/api/bot-configs/{session_key}"
            params = { "account_id": account_id } if account_id else None
            
            # Forward X-API-Key (nếu frontend gửi)
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}

            resp = await client.get(url, params=params, headers=headers)

            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 404:
                raise HTTPException(status_code=404, detail="Không tìm thấy bot config")
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Không thể lấy bot config: {resp.text}"
                )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy bot config: {str(e)}"
        )

@router.put("/bot-configs/me")
async def upsert_my_bot_config(
    request: Request,
    payload: dict, # Nhận payload thô
    current_user: User = Depends(get_current_user), # Dùng get_current_user
    db: AsyncSession = Depends(get_db)
):
    """
    Tạo hoặc cập nhật bot config cho user hiện tại (session_key = user.id)
    Body: { stop_minutes: int, account_id?: str }
    """
    try:
        user = current_user
        account_id = payload.get("account_id")
        session_key = await get_zalo_session_key(db, str(user.id), account_id)

        stop_minutes = payload.get("stop_minutes")
        if stop_minutes is None:
            raise HTTPException(status_code=400, detail="stop_minutes là bắt buộc")

        if not isinstance(stop_minutes, (int, float)) or stop_minutes < 0:
            raise HTTPException(status_code=400, detail="stop_minutes phải là số không âm")

        async with httpx.AsyncClient(timeout=15.0) as client:
            url = f"{ZALO_API_BASE_URL}/api/bot-configs/{session_key}"
            
            # Tạo payload cho zaloapi
            req_body = {
                "stop_minutes": int(stop_minutes)
            }
            account_id = payload.get("account_id")
            if account_id:
                req_body["account_id"] = str(account_id)
            
            # Forward X-API-Key (nếu frontend gửi)
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}

            resp = await client.put(url, json=req_body, headers=headers)
            if resp.status_code in (200, 201):
                return resp.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Không thể tạo/cập nhật bot config: {resp.text}"
                )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi upsert bot config: {str(e)}"
        )

@router.get("/bot-configs/me")
async def get_my_bot_config(
    request: Request,
    current_user: User = Depends(get_current_user),
    account_id: Optional[str] = None, # Lỗi NameError xảy ra vì 'Optional' bị thiếu
    db: AsyncSession = Depends(get_db)
):
    """
    Lấy bot config của user hiện tại (session_key = user.id) từ zaloapi
    """
    try:
        user = current_user
        session_key = await get_zalo_session_key(db, str(user.id), account_id)
        
        async with httpx.AsyncClient(timeout=15.0) as client:
            url = f"{ZALO_API_BASE_URL}/api/bot-configs/{session_key}"
            params = { "account_id": account_id } if account_id else None
            
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}

            resp = await client.get(url, params=params, headers=headers)

            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 404:
                raise HTTPException(status_code=404, detail="Không tìm thấy bot config")
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Không thể lấy bot config: {resp.text}"
                )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi lấy bot config: {str(e)}"
        )

@router.put("/bot-configs/me")
async def upsert_my_bot_config(
    request: Request,
    payload: dict, 
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Tạo hoặc cập nhật bot config cho user hiện tại (session_key = user.id)
    Body: { stop_minutes: int, account_id?: str }
    """
    try:
        user = current_user

        stop_minutes = payload.get("stop_minutes")
        if stop_minutes is None:
            raise HTTPException(status_code=400, detail="stop_minutes là bắt buộc")

        if not isinstance(stop_minutes, (int, float)) or stop_minutes < 0:
            raise HTTPException(status_code=400, detail="stop_minutes phải là số không âm")

        async with httpx.AsyncClient(timeout=15.0) as client:
            session_key = await get_zalo_session_key(db, str(user.id), payload.get("account_id"))
            req_body = {
                            "stop_minutes": int(stop_minutes)
                        }
            account_id = payload.get("account_id")
            if account_id:
                req_body["account_id"] = str(account_id)
            url = f"{ZALO_API_BASE_URL}/api/bot-configs/{session_key}"
            
            x_api_key = await api_key_header(request)
            headers = {"X-API-Key": x_api_key} if x_api_key else {}

            resp = await client.put(url, json=req_body, headers=headers)
            if resp.status_code in (200, 201):
                return resp.json()
            else:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail=f"Không thể tạo/cập nhật bot config: {resp.text}"
                )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Không thể kết nối đến zaloapi service"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi khi upsert bot config: {str(e)}"
        )
