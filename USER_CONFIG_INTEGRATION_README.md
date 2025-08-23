# Tích Hợp Hệ Thống Cấu Hình Người Dùng với ChatbotMobileStore

## Tổng Quan

Hệ thống này cho phép dangbaitudong gọi các API cấu hình từ ChatbotMobileStore và truyền `user_id` để quản lý cấu hình riêng biệt cho từng người dùng.

## Kiến Trúc Hệ Thống

```
Frontend (AutoPost) → dangbaitudong → ChatbotMobileStore
     ↓                    ↓                ↓
SettingsTab → user_config_controller → config_routes.py
```

## Cài Đặt

### 1. Cấu Hình Môi Trường

Tạo file `.env` trong thư mục `dangbaitudong/` với nội dung:

```env
# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/database_name

# ChatbotMobileStore API Configuration
CHATBOT_API_BASE_URL=http://localhost:8001

# JWT Configuration
SECRET_KEY=your-secret-key-here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Server Configuration
HOST=0.0.0.0
PORT=8000
```

### 2. Cấu Hình Frontend

Tạo file `.env` trong thư mục `AutoPost/` với nội dung:

```env
# API Configuration
VITE_API_BASE_URL=http://localhost:8000

# Environment
NODE_ENV=development
```

## API Endpoints

### Dangbaitudong (Proxy API)

Tất cả các API đều có prefix `/api/v1/user-config/`:

#### Persona Configuration
- `PUT /api/v1/user-config/persona/{user_id}` - Cập nhật tên và vai trò chatbot
- `GET /api/v1/user-config/persona/{user_id}` - Lấy cấu hình persona
- `DELETE /api/v1/user-config/persona/{user_id}` - Đặt lại về mặc định

#### Prompt Configuration
- `PUT /api/v1/user-config/prompt/{user_id}` - Cập nhật system prompt
- `GET /api/v1/user-config/prompt/{user_id}` - Lấy prompt tùy chỉnh
- `DELETE /api/v1/user-config/prompt/{user_id}` - Xóa prompt tùy chỉnh

#### Feature Configuration
- `PUT /api/v1/user-config/service-feature/{user_id}` - Bật/tắt tính năng dịch vụ
- `GET /api/v1/user-config/service-feature/{user_id}` - Lấy trạng thái tính năng dịch vụ
- `PUT /api/v1/user-config/accessory-feature/{user_id}` - Bật/tắt tính năng phụ kiện
- `GET /api/v1/user-config/accessory-feature/{user_id}` - Lấy trạng thái tính năng phụ kiện

#### Get All Configuration
- `GET /api/v1/user-config/all/{user_id}` - Lấy tất cả cấu hình

### ChatbotMobileStore (Backend API)

Các API gốc được gọi từ dangbaitudong:

- `PUT /config/persona/{user_id}`
- `GET /config/persona/{user_id}`
- `DELETE /config/persona/{user_id}`
- `PUT /config/prompt/{user_id}`
- `GET /config/prompt/{user_id}`
- `DELETE /config/prompt/{user_id}`
- `PUT /config/service-feature/{user_id}`
- `GET /config/service-feature/{user_id}`
- `PUT /config/accessory-feature/{user_id}`
- `GET /config/accessory-feature/{user_id}`

## Luồng Hoạt Động

### 1. Frontend Gọi API
```typescript
// SettingsTab.tsx
const response = await fetch(`${import.meta.env.VITE_API_BASE_URL}/api/v1/user-config/persona/${userId}`, {
  method: 'PUT',
  headers: { 
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({
    ai_name: config.ai_name,
    ai_role: config.ai_role
  })
});
```

### 2. Dangbaitudong Xử Lý
```python
# user_config_controller.py
@router.put("/user-config/persona/{user_id}")
async def set_persona_config(user_id: str, config: Dict[str, Any], ...):
    # Gọi API từ ChatbotMobileStore
    result = await call_chatbot_api(
        endpoint=f"/config/persona/{user_id}",
        method="PUT",
        data=config,
        user_id=user_id
    )
    return result
```

### 3. ChatbotMobileStore Lưu Trữ
```python
# config_routes.py
@router.put("/config/persona/{customer_id}")
async def set_persona_config(customer_id: str, config: PersonaConfig, ...):
    customer = get_or_create_customer(db, customer_id)
    customer.ai_name = config.ai_name
    customer.ai_role = config.ai_role
    db.commit()
    return {"message": "Cập nhật thành công"}
```

## Bảo Mật

### 1. Xác Thực
- Tất cả API endpoints yêu cầu JWT token
- Sử dụng middleware `get_current_user` để kiểm tra quyền truy cập

### 2. Phân Quyền
- Mỗi người dùng chỉ có thể truy cập cấu hình của mình
- `user_id` được truyền từ frontend và được validate

### 3. Kết Nối An Toàn
- Sử dụng HTTPS cho production
- Validate URL và endpoint trước khi gọi API

## Xử Lý Lỗi

### 1. Lỗi Kết Nối
```python
except httpx.RequestError as e:
    raise HTTPException(
        status_code=500, 
        detail=f"Không thể kết nối đến ChatbotMobileStore: {str(e)}"
    )
```

### 2. Lỗi API
```python
if response.status_code == 200:
    return response.json()
else:
    raise HTTPException(
        status_code=response.status_code, 
        detail=f"Lỗi từ ChatbotMobileStore: {response.text}"
    )
```

### 3. Lỗi Validation
```python
except Exception as e:
    raise HTTPException(status_code=500, detail=str(e))
```

## Cấu Hình Môi Trường

### Development
```env
CHATBOT_API_BASE_URL=http://localhost:8001
```

### Production
```env
CHATBOT_API_BASE_URL=https://chatbot-api.yourdomain.com
```

### Staging
```env
CHATBOT_API_BASE_URL=https://staging-chatbot-api.yourdomain.com
```

## Monitoring và Logging

### 1. Log API Calls
```python
import loguru

logger = loguru.logger

async def call_chatbot_api(endpoint: str, method: str, data: Dict[str, Any], user_id: str):
    logger.info(f"Calling ChatbotMobileStore API: {method} {endpoint} for user {user_id}")
    # ... API call logic
    logger.info(f"ChatbotMobileStore API response: {response.status_code}")
```

### 2. Metrics
- Số lượng API calls thành công/thất bại
- Thời gian phản hồi trung bình
- Số lượng lỗi kết nối

## Troubleshooting

### 1. Lỗi Kết Nối
- Kiểm tra `CHATBOT_API_BASE_URL` có đúng không
- Kiểm tra ChatbotMobileStore có đang chạy không
- Kiểm tra firewall và network

### 2. Lỗi Authentication
- Kiểm tra JWT token có hợp lệ không
- Kiểm tra middleware auth có hoạt động không

### 3. Lỗi Database
- Kiểm tra kết nối database
- Kiểm tra schema và permissions

## Testing

### 1. Unit Tests
```python
import pytest
from unittest.mock import patch

@pytest.mark.asyncio
async def test_set_persona_config():
    with patch('httpx.AsyncClient') as mock_client:
        mock_client.return_value.put.return_value.status_code = 200
        mock_client.return_value.put.return_value.json.return_value = {"message": "Success"}
        
        # Test logic here
```

### 2. Integration Tests
- Test kết nối thực tế với ChatbotMobileStore
- Test toàn bộ flow từ frontend đến backend

### 3. Load Tests
- Test performance với nhiều requests đồng thời
- Test timeout và retry logic

## Deployment

### 1. Docker
```dockerfile
# Thêm environment variables
ENV CHATBOT_API_BASE_URL=http://chatbot-api:8001
```

### 2. Kubernetes
```yaml
env:
- name: CHATBOT_API_BASE_URL
  value: "http://chatbot-api-service:8001"
```

### 3. CI/CD
- Tự động test trước khi deploy
- Validate environment variables
- Health check endpoints

## Ghi Chú Quan Trọng

1. **user_id**: Luôn được truyền từ frontend và được validate
2. **Error Handling**: Xử lý lỗi một cách graceful
3. **Logging**: Ghi log tất cả API calls để debug
4. **Security**: Validate input và output
5. **Performance**: Sử dụng connection pooling cho HTTP client
6. **Monitoring**: Theo dõi health của cả hai hệ thống 