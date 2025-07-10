import os
from app.celery_app import celery_app

"""
File này dùng để khởi động Celery beat scheduler.

Cách sử dụng:
    - Chạy beat scheduler: python celery_beat.py
    - Hoặc sử dụng lệnh Celery trực tiếp: celery -A celery_beat.celery_app beat --loglevel=info
"""

# Cấu hình các task định kỳ
celery_app.conf.beat_schedule = {
    'check-scheduled-posts-every-minute': {
        'task': 'publish_scheduled_posts',
        'schedule': 10.0,  # Chạy mỗi 60 giây
        'options': {'queue': 'default'},  # Đảm bảo task được đưa vào queue mặc định
    },
}

if __name__ == '__main__':
    # Khởi động Celery beat scheduler
    os.system('celery -A celery_beat.celery_app beat --loglevel=info')