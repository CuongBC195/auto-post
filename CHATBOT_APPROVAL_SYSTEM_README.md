# Hệ Thống Phê Duyệt Chatbot Subscription

## Tổng quan
Hệ thống đã được cập nhật để yêu cầu admin phê duyệt trước khi kích hoạt gói đăng ký chatbot mới. Khi admin phê duyệt gói mới, hệ thống sẽ tự động xóa các gói cũ của người dùng đó.

## Thay đổi chính

### 1. Database Schema
- Thêm trường `status` vào bảng `user_chatbot_subscriptions`
- Giá trị mặc định: `'pending'` (chờ phê duyệt)
- Các giá trị có thể: `'pending'`, `'approved'`, `'rejected'`
- Trường `is_active` mặc định là `false` (chỉ active khi admin phê duyệt)

### 2. Backend API
#### Endpoints mới:
- `GET /api/v1/chatbot-subscriptions/admin/subscriptions/pending` - Lấy danh sách subscription chờ phê duyệt
- `POST /api/v1/chatbot-subscriptions/admin/subscriptions/{id}/approve` - Admin phê duyệt subscription
- `POST /api/v1/chatbot-subscriptions/admin/subscriptions/{id}/reject` - Admin từ chối subscription

#### Logic xử lý:
- Khi tạo subscription mới: `status = 'pending'`, `is_active = false`
- Khi admin phê duyệt: 
  - `status = 'approved'`, `is_active = true`
  - Tự động xóa các gói cũ của user
  - Tạo/cập nhật API key với scopes từ plan
- Khi admin từ chối: `status = 'rejected'`, `is_active = false`

### 3. Frontend Admin
- Hiển thị trạng thái subscription (Chờ phê duyệt/Đã phê duyệt/Đã từ chối)
- Nút phê duyệt (✓) và từ chối (✗) cho các subscription đang chờ
- Hiển thị tên người dùng thay vì user_id

## Cách sử dụng

### 1. Chạy Migration
```bash
cd dangbaitudong
python scripts/add_status_to_chatbot_subscriptions.py
```

### 2. Quy trình hoạt động
1. **Người dùng đăng ký gói mới**
   - Subscription được tạo với `status = 'pending'`
   - Gói cũ vẫn hoạt động cho đến khi admin phê duyệt gói mới

2. **Admin xem danh sách chờ phê duyệt**
   - Vào tab "Đăng ký" trong AdminChatbotPermissions
   - Các subscription có `status = 'pending'` sẽ hiển thị nút phê duyệt/từ chối

3. **Admin phê duyệt**
   - Click nút ✓ để phê duyệt
   - Hệ thống tự động:
     - Xóa các gói cũ của user
     - Kích hoạt gói mới
     - Cập nhật API key

4. **Admin từ chối**
   - Click nút ✗ để từ chối
   - Subscription chuyển sang `status = 'rejected'`
   - Gói cũ vẫn hoạt động

## Lợi ích

### 1. Kiểm soát tốt hơn
- Admin có thể kiểm tra và phê duyệt từng đăng ký
- Tránh spam và đăng ký không hợp lệ

### 2. Quản lý gói cước
- Tự động xóa gói cũ khi phê duyệt gói mới
- Đảm bảo mỗi user chỉ có một gói active

### 3. Bảo mật
- API key chỉ được tạo sau khi admin phê duyệt
- Kiểm soát quyền truy cập chatbot

## Lưu ý kỹ thuật

### 1. Database
- Cần chạy migration script trước khi sử dụng
- Các bản ghi cũ sẽ được cập nhật tự động

### 2. API
- Endpoint phê duyệt yêu cầu quyền admin
- Sử dụng transaction để đảm bảo tính nhất quán

### 3. Frontend
- Cập nhật types để bao gồm trường `status`
- UI hiển thị trạng thái và nút thao tác phù hợp

## Troubleshooting

### 1. Lỗi "Column 'status' does not exist"
- Chạy migration script: `python scripts/add_status_to_chatbot_subscriptions.py`

### 2. Subscription không hiển thị nút phê duyệt
- Kiểm tra `status` có phải là `'pending'` không
- Kiểm tra quyền admin

### 3. Lỗi khi phê duyệt
- Kiểm tra log backend
- Đảm bảo subscription tồn tại và có `status = 'pending'` 