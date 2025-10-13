from celery import Celery
from app.configs.settings import settings
import os
from celery.schedules import crontab
# Cấu hình Celery
celery_app = Celery(
    'dangbaitudong',
    broker=settings.CELERY_BROKER_URL,  # Sử dụng Redis làm message broker
    backend=settings.CELERY_RESULT_BACKEND,  # Sử dụng Redis làm result backend
    include=['app.tasks.content_publisher_tasks', 'app.tasks.sync_tasks', 'app.tasks.soft_delete_tasks']  # Import các module chứa task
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
    # Cấu hình để tất cả các task đều được xử lý bởi cùng một worker
    task_default_queue='default',
    task_routes=None,  # Đảm bảo không có routing đặc biệt
)

# Tự động tìm và đăng ký các task từ các module được chỉ định
celery_app.autodiscover_tasks(['app.tasks'])

# Cho phép gọi task đồng bộ khi chạy trong chế độ debug/development
celery_app.conf.task_always_eager = settings.CELERY_TASK_ALWAYS_EAGER
# settings.CELERY_TASK_ALWAYS_EAGER

celery_app.conf.beat_schedule = {
    'check-scheduled-posts-every-minute': {
        'task': 'publish_scheduled_posts',
        'schedule': 10.0,
        'options': {'queue': 'default'},
    },
    'cleanup-old-media-daily': {
        'task': 'cleanup_old_media',
        'schedule': 86400.0,  # Chạy mỗi 24 giờ (86400 giây)
        'options': {'queue': 'default'},
    },
    'sync-api-data-daily-at-3am': {
        'task': 'scheduled_sync_from_api_and_export',
        'schedule': crontab(hour=3, minute=0),
        'options': {'queue': 'default'},
    },
    'sync-user-urls-daily-at-3am': {
        'task': 'sync_user_urls_daily',
        'schedule': crontab(hour=3, minute=0),
        'options': {'queue': 'default'},
    },
    'purge-soft-deleted-records-daily-at-1am': {
        'task': 'purge_soft_deleted_records',
        'schedule': crontab(hour=1, minute=0),
        'options': {'queue': 'default'},
    },
}
# celery -A app.celery_app beat --loglevel=info
