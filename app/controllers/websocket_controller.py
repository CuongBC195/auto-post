# main.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Request
from typing import List
import json

router = APIRouter()

# Danh sách các kết nối đang hoạt động
active_connections: List[WebSocket] = []

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            print(f"Client gửi: {data}")
            await websocket.send_text(f"Bạn đã gửi: {data}")
    except WebSocketDisconnect:
        print("Client ngắt kết nối")
        active_connections.remove(websocket)

# API để giả lập worker gửi tin nhắn đến tất cả client
@router.post("/notify")
async def notify_all_clients():
    for connection in active_connections:
        await connection.send_text("✅ Nội dung đã được tạo thành công!")
    return {"message": "Đã gửi đến tất cả frontend"}

# API nhận dữ liệu từ worker và gửi tới websocket client
@router.post("/push-to-websocket")
async def push_to_websocket(request: Request):
    data = await request.json()
    for ws in active_connections:
        try:
            await ws.send_text(json.dumps(data, ensure_ascii=False))
        except Exception:
            pass
    return {"message": "Đã gửi tới tất cả websocket client"}
