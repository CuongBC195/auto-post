# Khắc phục Lazy Loading Issues trong SQLAlchemy

## Vấn đề

### Lỗi: `greenlet_spawn has not been called`
```
greenlet_spawn has not been called; can't call await_only() here. 
Was IO attempted in an unexpected place?
```

### Lỗi: `ResponseValidationError`
```
fastapi.exceptions.ResponseValidationError: <exception str() failed>
```

## Nguyên nhân

Cả hai lỗi này đều có cùng nguyên nhân cốt lõi:

1. **SQLAlchemy Lazy Loading**: Khi trả về một đối tượng SQLAlchemy từ repository, các mối quan hệ (relationships) không được tải ngay lập tức.

2. **FastAPI Serialization**: Khi FastAPI cố gắng serialize đối tượng để tạo response, nó truy cập vào các thuộc tính của đối tượng, bao gồm cả relationships.

3. **Async Context Issues**: Quá trình serialize diễn ra trong một context không phải async, nhưng SQLAlchemy cần thực hiện I/O bất đồng bộ để tải relationships.

4. **Conflict**: Điều này tạo ra xung đột giữa môi trường sync (serialization) và async (database query).

## Giải pháp

### Cách 1: Eager Loading (Đã thử - không hiệu quả hoàn toàn)
```python
# Trong repository
result = await db.execute(
    select(ChatbotPlan)
    .options(selectinload(ChatbotPlan.services))
    .filter(ChatbotPlan.id == plan_id)
)
```

**Vấn đề**: Vẫn có thể xảy ra lazy loading trong một số trường hợp edge case.

### Cách 2: Manual Serialization (Đang áp dụng)
```python
# Trong controller
plan = await ChatbotSubscriptionService.update_plan(db, plan_id, data)

# Convert SQLAlchemy object to dict
plan_dict = {
    "id": plan.id,
    "name": plan.name,
    "description": plan.description,
    "monthly_price": plan.monthly_price,
    "created_at": plan.created_at,
    "updated_at": plan.updated_at,
    "services": [
        {
            "id": service.id,
            "name": service.name,
            "description": service.description,
            "base_price": service.base_price,
            "created_at": getattr(service, 'created_at', None),
            "updated_at": getattr(service, 'updated_at', None)
        }
        for service in plan.services
    ]
}

return plan_dict
```

**Ưu điểm**: 
- Kiểm soát hoàn toàn quá trình serialization
- Tránh hoàn toàn lazy loading
- Có thể handle các trường optional

### Cách 3: Pydantic from_orm() (Alternative)
```python
# Sử dụng Pydantic model
from app.dto.chatbot_plan_dto import ChatbotPlanRead

plan = await ChatbotSubscriptionService.update_plan(db, plan_id, data)
return ChatbotPlanRead.from_orm(plan)
```

**Vấn đề**: Vẫn có thể gặp lazy loading nếu relationships chưa được tải.

## Các trường hợp cần chú ý

### 1. Relationships (quan hệ 1-nhiều, nhiều-nhiều)
```python
# Có thể gây lazy loading
plan.services  # List[ChatbotService]
service.plans  # List[ChatbotPlan] (backref)
```

### 2. Nested Objects
```python
# Có thể gây lazy loading
user.subscription.plan.services
```

### 3. Optional Fields
```python
# Dùng getattr để tránh AttributeError
"created_at": getattr(service, 'created_at', None)
```

## Best Practices

### 1. Luôn convert SQLAlchemy objects thành dict trong controller
```python
# ❌ Không nên
return sqlalchemy_object

# ✅ Nên
return {
    "field1": obj.field1,
    "field2": obj.field2,
    # ...
}
```

### 2. Sử dụng getattr cho optional fields
```python
# ❌ Có thể lỗi AttributeError
"created_at": service.created_at

# ✅ An toàn
"created_at": getattr(service, 'created_at', None)
```

### 3. Eager load trong repository khi cần thiết
```python
# Nếu biết chắc sẽ cần relationships
.options(selectinload(Model.relationship))
```

### 4. Test cẩn thận với relationships
- Test create/update/delete
- Test với empty relationships
- Test với nested relationships

## Code đã sửa

### Endpoints đã được cập nhật:
- ✅ `POST /admin/services` - Create service
- ✅ `PUT /admin/services/{id}` - Update service  
- ✅ `POST /admin/plans` - Create plan
- ✅ `PUT /admin/plans/{id}` - Update plan

### Endpoints cần kiểm tra thêm:
- `GET /admin/services` - List services
- `GET /admin/plans` - List plans  
- `GET /admin/subscriptions` - List subscriptions

## Testing

### Test manual serialization
```bash
# Test create plan
curl -X POST "http://localhost:8000/api/v1/chatbot-subscriptions/admin/plans" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test Plan",
    "description": "Test description", 
    "monthly_price": 100000,
    "service_ids": []
  }'

# Test update plan
curl -X PUT "http://localhost:8000/api/v1/chatbot-subscriptions/admin/plans/PLAN_ID" \
  -H "Authorization: Bearer TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Updated Plan",
    "description": "Updated description",
    "monthly_price": 150000,
    "service_ids": []
  }'
```

### Expected results:
- ✅ No `greenlet_spawn` errors
- ✅ No `ResponseValidationError`
- ✅ Proper JSON response
- ✅ All fields populated correctly

## Troubleshooting

### Lỗi vẫn còn sau khi sửa
1. Kiểm tra có endpoint nào khác chưa sửa
2. Restart backend server
3. Kiểm tra database migration đã chạy chưa
4. Test với database mới (clean state)

### AttributeError cho timestamps
1. Chạy migration để thêm `created_at`, `updated_at`
2. Sử dụng `getattr(obj, 'field', None)` cho safety

### Performance issues
1. Eager loading chỉ khi cần thiết
2. Limit số lượng records trong list endpoints
3. Pagination cho large datasets 