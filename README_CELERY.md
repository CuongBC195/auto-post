# Hướng dẫn sử dụng Celery trong ứng dụng Đăng Bài Tự Động

## Giới thiệu

Ứng dụng đã được tích hợp Celery để xử lý các tác vụ nặng và định kỳ như đăng bài lên mạng xã hội. Celery giúp thực hiện các tác vụ này một cách bất đồng bộ, cải thiện hiệu suất và trải nghiệm người dùng.

## Cài đặt

1. Cài đặt Redis (Message Broker cho Celery)

   - Windows: Tải và cài đặt Redis từ https://github.com/tporadowski/redis/releases
   - Linux: `sudo apt-get install redis-server`
   - macOS: `brew install redis`

2. Cài đặt các thư viện Python cần thiết:

   ```bash
   pip install -r requirements.txt
   ```

## Cấu hình

Cấu hình Celery được định nghĩa trong các file sau:

- `app/celery_app.py`: Cấu hình chính của Celery
- `app/configs/settings.py`: Các biến môi trường cho Celery
- `celery_worker.py`: File để khởi động Celery worker
- `celery_beat.py`: File để khởi động Celery beat scheduler

## Chạy ứng dụng

### 1. Khởi động Redis

- Windows: Mở Redis server
- Linux/macOS: `redis-server`

### 2. Khởi động Celery Worker

```bash
python celery_worker.py
```

Hoặc sử dụng lệnh Celery trực tiếp:

```bash
celery -A celery_worker.celery_app worker --loglevel=info
```

### 3. Khởi động Celery Beat (cho các tác vụ định kỳ)

```bash
python celery_beat.py
```

Hoặc sử dụng lệnh Celery trực tiếp:

```bash
celery -A celery_beat.celery_app beat --loglevel=info
```

### 4. Khởi động ứng dụng FastAPI

```bash
python main.py
```

## Giám sát Celery với Flower

Celery Flower là một công cụ giám sát cho Celery. Để khởi động Flower:

```bash
celery -A celery_worker.celery_app flower --port=5555
```

Sau đó, truy cập http://localhost:5555 để xem giao diện giám sát Celery.

## Các tác vụ Celery đã được tích hợp

1. `publish_scheduled_posts`: Kiểm tra và đăng các bài viết đã lên lịch (chạy mỗi phút)
2. `publish_single_post`: Đăng một bài viết cụ thể ngay lập tức

## Lưu ý

- Đảm bảo Redis đang chạy trước khi khởi động Celery
- Trong môi trường phát triển, bạn có thể đặt `CELERY_TASK_ALWAYS_EAGER=True` trong file `.env` để chạy các task đồng bộ
- Kiểm tra logs của Celery worker để debug nếu có lỗi xảy ra