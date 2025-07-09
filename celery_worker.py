import os
from app.celery_app import celery_app

"""
File này dùng để khởi động Celery worker.

Cách sử dụng:
    - Chạy worker: python celery_worker.py
    - Hoặc sử dụng lệnh Celery trực tiếp: celery -A celery_worker.celery_app worker --loglevel=info
"""

if __name__ == '__main__':
    # Khởi động Celery worker
    os.system('celery -A celery_worker.celery_app worker --loglevel=info')