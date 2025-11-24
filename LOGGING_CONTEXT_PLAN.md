# Kế hoạch logging & context cho `dangbaitudong`

## 1. Mục tiêu & phạm vi

- **Mục tiêu**
  - Chuẩn hoá cách gắn context (correlation id, trace) cho log của service `dangbaitudong`.
  - Cho phép **truy vết từng request** từ controller → service → repository → service khác, dùng cùng một `trace.id`.
  - Chỉ log chi tiết ở mức **lỗi** cho từng hàm (controller/service/repository), hạn chế log normal flow.

- **Phạm vi giai đoạn đầu**
  - Áp dụng cho service `dangbaitudong` (FastAPI).
  - Tập trung vào **kiến trúc & cấu trúc log**, chưa yêu cầu implement chi tiết cho tất cả controller.
  - Làm mẫu truy vết theo **từng controller** lần lượt.

---

## 2. Quản lý context với `asgi-correlation-id`

### 2.1. Nguyên tắc chung

- Dùng thư viện `asgi-correlation-id` để:
  - Sinh / đọc `correlation id` cho mỗi request HTTP.
  - Lưu `correlation id` vào **contextvar** toàn cục.
  - Tự động gắn `correlation id` vào mọi log được ghi trong request đó.

- Lớp context cơ bản:
  - **`trace.id`**: id duy nhất của request xuyên suốt toàn bộ call chain.
  - **`span.id`** (tùy chọn): id cho từng đoạn xử lý (controller / service / repository). Có thể mở rộng sau.

### 2.2. Tích hợp hạ tầng (tổng quát, không ghi chi tiết code)

- **Middleware** (trong `main.py`):
  - Thêm `CorrelationIdMiddleware` ở mức app.
  - Đọc / ghi header chuẩn (ví dụ: `X-Request-ID` hoặc `X-Correlation-ID`).

- **Logger config chung**:
  - Cấu hình logger Python để:
    - Ghi log ra file (chuẩn bị cho Filebeat).
    - Sử dụng formatter JSON, trong đó luôn có:
      - `@timestamp`
      - `log.level`
      - `service.name` (ví dụ: `"dangbaitudong-api"`)
      - `trace.id` (lấy từ `asgi-correlation-id`)
      - `span.id` (nếu có)

---

## 3. Cấu trúc truy vết: controller → service → repository → service khác

### 3.1. Tầng controller

- Mỗi **controller** (file trong `app/controllers`) được xem là **entry point nghiệp vụ**.
- Mỗi **hàm endpoint** trong controller:
  - Được bọc bởi một cơ chế chung (decorator / helper) để:
    - Gắn metadata định vị: `source.controller`, `source.function`, `event.action`, `event.category`.
    - Khi xảy ra lỗi: ghi log ERROR với đầy đủ context.
  - Không bắt buộc log khi normal flow, trừ các điểm nghiệp vụ đặc biệt.

### 3.2. Tầng service

- Các lớp/hàm service (xử lý nghiệp vụ) phải tuân theo:
  - Không tự tạo `trace.id` mới, **chỉ sử dụng lại** context có sẵn.
  - Khi log lỗi trong service:
    - Dùng cùng `trace.id`.
    - Bổ sung `source.layer = "service"`.
    - Ghi rõ `source.function` (tên hàm service).
    - Gắn các key nghiệp vụ chính (vd: `user.id`, `order.id`, `subscription.id`, `provider`, ...).

### 3.3. Tầng repository

- Repository (làm việc với DB):
  - Khi lỗi DB / query, log ở mức ERROR với:
    - `source.layer = "repository"`.
    - `source.function` là hàm repository.
    - `db.table`, `db.operation` (vd: `SELECT`, `INSERT`).
  - Vẫn dùng chung `trace.id` để có thể nhìn toàn bộ flow.

### 3.4. Gọi sang service khác (nội bộ / external)

- Khi từ `dangbaitudong` gọi sang:
  - **Chatbot API**, **Zalo API**, hoặc service nội bộ khác:
    - Truyền `trace.id` qua header (ví dụ `X-Request-ID`).
    - Ở service nhận, cũng dùng `asgi-correlation-id` (giai đoạn sau) để tiếp tục trace chain.
  - Log tích hợp (integration layer) có thể dùng:
    - `source.layer = "integration"`.
    - `integration.target` (vd: `"chatbot-service"`, `"zaloapi"`).

---

## 4. Chính sách log theo từng hàm

- **Mức log mặc định** cho controller/service/repository:
  - Chỉ bắt buộc ghi log ở **ERROR** (hoặc cao hơn) khi có ngoại lệ.
  - NORMAL flow không bắt buộc log, tránh spam.

- **Khi có lỗi**:
  - Ghi **01 bản ghi log** đầy đủ context cho mỗi lỗi ở vị trí phù hợp nhất (thường là tầng gần business hơn).
  - Có thể re-raise exception để middleware xử lý HTTP response, nhưng **không log trùng nhiều lần** cho cùng một lỗi.

- **Mã lỗi tra cứu (error reference)**:
  - Mỗi lần log lỗi cần có thêm một trường mã lỗi tra cứu, ví dụ `error.ref_id` (chuỗi ngắn, dễ đọc, dễ copy, vd: `"ABCDE"`, `"ERR-5F3A2"`).
  - Mã này được đưa vào **cả response JSON trả về cho client** lẫn bản ghi log trong Elasticsearch.
  - Khi người dùng gửi mã lỗi cho đội hỗ trợ, chỉ cần search theo `error.ref_id` là tìm được **toàn bộ log chi tiết** liên quan đến lần lỗi đó.

- **Truy vết theo từng controller**:
  - Kế hoạch rollout:
    - Chọn một controller (vd: `order_controller`) ⇒ chuẩn hóa luồng log từ:
      - `OrderController` → `OrderService` → `OrderRepository` → các service tích hợp.
    - Sau khi ổn định, chuyển sang controller tiếp theo (vd: `chatbot_controller`, `zalo_controller`, ...).
  - Mỗi controller sẽ có một **sơ đồ call chain** riêng để đảm bảo truy vết được.

---

## 5. Mẫu cấu trúc log (điều chỉnh cho dự án)

> Đây là **mẫu khung** cho một bản ghi log (theo JSON), chia thành 4 nhóm. Một số field sẽ được hạ tầng tự fill, một số field dev phải truyền vào.

### 5.1. Nhóm 1 – Hạ tầng (tự động / cấu hình logger)

- `@timestamp`: thời gian chuẩn ISO8601.
- `log.level`: `ERROR`, `WARNING`, (tuỳ lúc dùng).
- `service.name`: ví dụ `"dangbaitudong-api"`.
- `service.environment`: `dev` / `staging` / `prod`.
- `trace.id`: lấy từ `asgi-correlation-id`.
- `span.id`: optional, dùng khi cần tách nhỏ từng đoạn.

### 5.2. Nhóm 2 – Định vị code (dev phải gắn)

- `event.action`: tên hành động nghiệp vụ, ví dụ:
  - `"order.create"`, `"chatbot.generate_reply"`, `"zalo.oa.sync"`, ...
- `event.category`: nhóm lớn, ví dụ:
  - `"order"`, `"chatbot"`, `"zalo"`, `"auth"`, `"admin"`.
- `source.controller`: tên controller, ví dụ: `"order_controller"`.
- `source.function`: tên hàm cụ thể, ví dụ:
  - `"create_order"` (controller),
  - `"create_order_service"` (service),
  - `"insert_order"` (repository).
- `source.layer`: `"controller"` / `"service"` / `"repository"` / `"integration"`.

### 5.3. Nhóm 3 – Ngữ cảnh nghiệp vụ (dev phải gắn)

- Thông tin user / subscription:
  - `user.id`
  - `user.email` (nếu cần).
  - `subscription.id`
  - `subscription.plan`
- Thông tin đối tượng chính theo từng domain:
  - Order: `order.id`, `order.amount`, `order.status`.
  - Chatbot: `chatbot.session_id`, `chatbot.channel` (web/zalo/facebook), `chatbot.bot_id`.
  - Zalo: `zalo.oa_id`, `zalo.user_id`, `zalo.conversation_id`.
  - Task / Celery: `task.id`, `task.name`.
- Tham số đầu vào quan trọng (đã mask dữ liệu nhạy cảm nếu có):
  - `request.method`, `request.path`.
  - `request.query` (đã rút gọn nếu dài).

### 5.4. Nhóm 4 – Kết quả / lỗi

- `message`: mô tả dễ đọc cho con người.
- `error.type`: `"AppException"`, `"BadRequestException"`, `"ExternalAPIException"`, `"Exception"`, ...
- `error.code`: mã lỗi nội bộ (lấy từ `AppException.error_code` nếu có).
- `error.ref_id`: **mã lỗi hiển thị cho người dùng** (ngắn, duy nhất cho từng lần lỗi), dùng để tra cứu log.
- `error.stack_trace`: chuỗi stack trace (có thể rút gọn).
- `http.status_code`: mã HTTP cuối cùng trả về.
- `process.duration_ms`: thời gian xử lý đoạn code/hàm đó.

---

## 6. Định hướng cho các service khác

- Khi triển khai cho các service khác (vd: `ChatbotMobileStore`, `zaloapi`, ...):
  - **Dùng cùng chuẩn field** như trên (`trace.id`, `service.name`, `event.action`, ...).
  - Cùng header truyền `trace.id` giữa các service.
  - Mỗi service chỉ cần:
    - Thêm `asgi-correlation-id` (hoặc cơ chế tương đương nếu không phải ASGI).
    - Dùng chung module cấu hình logger (hoặc ít nhất là chung schema JSON).

- Mục tiêu cuối:
  - Từ một `trace.id`, có thể mở Kibana/Elasticsearch để xem toàn bộ:
    - Request vào `dangbaitudong`.
    - Gọi sang `ChatbotMobileStore`, `zaloapi`, ...
    - Log ở tất cả layer (controller/service/repository/integration) được xâu chuỗi rõ ràng.

---

## 7. Kế hoạch task & thứ tự controller

- **Task 1 – Hạ tầng log & context (làm trước)**
  - Thêm `CorrelationIdMiddleware` (`asgi-correlation-id`) vào `main.py`.
  - Cấu hình logger JSON chung (ghi file log, gồm: `@timestamp`, `log.level`, `service.*`, `trace.id`, `span.id`).
  - Chuẩn hoá schema log theo 4 nhóm ở mục 5, bao gồm cả `error.ref_id`.

- **Task 2 – Middleware & response lỗi**
  - Điều chỉnh `ErrorHandlerMiddleware` để:
    - Luôn ghi log lỗi với đầy đủ context, kèm `error.code` và `error.ref_id`.
    - Trả về response JSON cho client có chứa `error.code`, `error.ref_id`, `message`.
  - Đảm bảo mọi `AppException` và lỗi không xác định đều đi qua cùng một luồng xử lý.

- **Task 3 – Decorator / helper cho controller & service**
  - Tạo decorator chung để bọc các endpoint controller, tự động:
    - Gắn metadata định vị (`source.controller`, `source.function`, `event.action`, `event.category`).
    - Khi có exception: tạo `error.ref_id`, ghi log ERROR một lần, sau đó re-raise.
  - Định nghĩa quy ước đặt `event.action`, `event.category` cho từng domain (order, chatbot, zalo, auth, ...).

- **Task 4 – Rollout theo từng controller (ưu tiên)**
  - **Đợt 1 – Controller liên quan đến đơn hàng & dòng tiền**:
    - `order_controller`, `order_chatcustom_controller`.
  - **Đợt 2 – Controller chatbot & tương tác người dùng**:
    - `chatbot_controller`, `chatbot_subscription_controller`, `websocket_controller`.
  - **Đợt 3 – Controller Zalo & webhook**:
    - `zalo_controller`, `zalo_oa_webhook_controller`, `zalo_oa_controller`, `staffzalo_controller`, `zalo_ignored_controller`, `zalo_bot_config_controller`.
  - **Đợt 4 – Các controller còn lại** (CRUD sản phẩm, cấu hình, admin, ...):
    - `user_controller`, `subscription_controller`, `admin_controller`, `user_config_controller`, `brand_controller`, `service_controller`, `device_*_controller`, `product_component_controller`, `category_controller`, `property_controller`, `warranty_service_controller`, `faq_mobile_controller`, `document_controller`, `file_upload_controller`, `youtube_controller`, `facebook_controller`, `instagram_controller`, `scheduled_video_controller`, `task_controller`, `user_sync_url_controller`, `chatbot_js_settings_controller`, `user_device_from_url_router`, ...

- **Task 5 – Áp dụng cho các service khác**
  - Chuẩn hoá logger và context tương tự cho `ChatbotMobileStore`, `zaloapi`, ...
  - Đảm bảo tất cả service đều hiểu và duy trì `trace.id`, `error.ref_id` để hỗ trợ tra cứu chéo.
