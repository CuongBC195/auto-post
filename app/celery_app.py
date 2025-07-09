from celery import Celery
from app.configs.settings import settings
import os

# Cấu hình Celery
celery_app = Celery(
    'dangbaitudong',
    broker=settings.CELERY_BROKER_URL,  # Sử dụng Redis làm message broker
    backend=settings.CELERY_RESULT_BACKEND,  # Sử dụng Redis làm result backend
    include=['app.tasks.content_publisher_tasks']  # Import các module chứa task
)

# Cấu hình tùy chọn cho Celery
celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='Asia/Ho_Chi_Minh',
    enable_utc=False,
    task_track_started=True,
    worker_hijack_root_logger=False,
    task_time_limit=1800,  # 30 phút timeout cho mỗi task
    broker_connection_retry_on_startup=True,
)

# Tự động tìm và đăng ký các task từ các module được chỉ định
celery_app.autodiscover_tasks(['app.tasks'])

# Cho phép gọi task đồng bộ khi chạy trong chế độ debug/development
celery_app.conf.task_always_eager = False
# settings.CELERY_TASK_ALWAYS_EAGER