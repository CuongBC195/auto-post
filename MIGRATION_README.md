# Migration: Thêm Timestamps cho Chatbot Tables

## Vấn đề
Bảng `chatbot_plans` và `chatbot_services` thiếu các trường `created_at` và `updated_at`, gây ra lỗi `ResponseValidationError` khi tạo plan mới.

## Giải pháp
Thêm các trường timestamps vào database models và DTOs.

## Các bước thực hiện

### 1. Cập nhật Models (Đã hoàn thành)
- ✅ `app/models/chatbot_plan.py` - Thêm `created_at`, `updated_at`
- ✅ `app/models/chatbot_service.py` - Thêm `created_at`, `updated_at`

### 2. Cập nhật DTOs (Đã hoàn thành)
- ✅ `app/dto/chatbot_plan_dto.py` - Thêm `created_at`, `updated_at`
- ✅ `app/dto/chatbot_service_dto.py` - Thêm `created_at`, `updated_at`

### 3. Chạy Migration Script

#### Cách 1: Sử dụng script Python
```bash
cd dangbaitudong
python scripts/add_timestamps_to_chatbot_tables.py
```

**Lưu ý**: Cập nhật password database trong script trước khi chạy.

#### Cách 2: Sử dụng SQL trực tiếp
```sql
-- Kết nối database và chạy các lệnh sau:

-- Thêm cột cho chatbot_plans
ALTER TABLE chatbot_plans 
ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Thêm cột cho chatbot_services
ALTER TABLE chatbot_services 
ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Cập nhật giá trị cho bản ghi hiện có
UPDATE chatbot_plans 
SET created_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP 
WHERE created_at IS NULL;

UPDATE chatbot_services 
SET created_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP 
WHERE created_at IS NULL;
```

#### Cách 3: Sử dụng Alembic (Nếu có)
```bash
# Tạo migration mới
alembic revision --autogenerate -m "Add timestamps to chatbot tables"

# Chạy migration
alembic upgrade head
```

### 4. Kiểm tra kết quả
```sql
-- Kiểm tra cấu trúc bảng
\d chatbot_plans
\d chatbot_services

-- Kiểm tra dữ liệu
SELECT id, name, created_at, updated_at FROM chatbot_plans LIMIT 5;
SELECT id, name, created_at, updated_at FROM chatbot_services LIMIT 5;
```

## Kết quả mong đợi

### Trước khi migration:
```
❌ ResponseValidationError: <exception str() failed>
```

### Sau khi migration:
```
✅ Plan được tạo thành công
✅ Response model validation pass
✅ Không còn lỗi ResponseValidationError
```

## Troubleshooting

### Lỗi 1: "column does not exist"
- Kiểm tra tên bảng và cột có đúng không
- Chạy lại migration script

### Lỗi 2: "permission denied"
- Kiểm tra quyền database user
- Sử dụng user có quyền ALTER TABLE

### Lỗi 3: "connection failed"
- Kiểm tra thông tin kết nối database
- Đảm bảo database đang chạy

## Rollback (Nếu cần)

```sql
-- Xóa cột timestamps (chỉ khi cần thiết)
ALTER TABLE chatbot_plans DROP COLUMN IF EXISTS created_at;
ALTER TABLE chatbot_plans DROP COLUMN IF EXISTS updated_at;
ALTER TABLE chatbot_services DROP COLUMN IF EXISTS created_at;
ALTER TABLE chatbot_services DROP COLUMN IF EXISTS updated_at;
```

## Lưu ý quan trọng

1. **Backup database** trước khi chạy migration
2. **Test trên môi trường dev** trước
3. **Kiểm tra ứng dụng** sau khi migration
4. **Ghi nhận thay đổi** để dễ dàng rollback

## Sau khi migration

1. **Restart backend** để load models mới
2. **Test tạo plan mới** để kiểm tra
3. **Kiểm tra API responses** có đúng format không
4. **Verify frontend** hiển thị đúng dữ liệu 