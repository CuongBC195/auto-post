import os
import sys
import subprocess
import importlib.util

"""
File này kiểm tra cài đặt Celery và Redis trên hệ thống.

Cách sử dụng:
    python check_celery.py
"""

def check_python_package(package_name):
    spec = importlib.util.find_spec(package_name)
    if spec is None:
        print(f"❌ Gói {package_name} chưa được cài đặt. Vui lòng chạy 'pip install {package_name}'")
        return False
    print(f"✅ Gói {package_name} đã được cài đặt")
    return True

def check_redis():
    try:
        import redis
        client = redis.Redis(host='localhost', port=6379, db=0)
        client.ping()
        print("✅ Redis server đang chạy và có thể kết nối")
        return True
    except redis.ConnectionError:
        print("❌ Không thể kết nối đến Redis server. Vui lòng đảm bảo Redis đang chạy.")
        return False
    except ImportError:
        print("❌ Gói redis-py chưa được cài đặt. Vui lòng chạy 'pip install redis'")
        return False

def check_celery_config():
    try:
        from app.celery_app import celery_app
        print(f"✅ Cấu hình Celery đã được tải")
        print(f"  - Broker URL: {celery_app.conf.broker_url}")
        print(f"  - Result Backend: {celery_app.conf.result_backend}")
        return True
    except Exception as e:
        print(f"❌ Lỗi khi tải cấu hình Celery: {e}")
        return False

def main():
    print("\n===== KIỂM TRA CÀI ĐẶT CELERY =====\n")
    
    # Kiểm tra các gói Python
    packages_ok = True
    for package in ['celery', 'redis', 'flower']:
        if not check_python_package(package):
            packages_ok = False
    
    # Kiểm tra Redis
    redis_ok = check_redis()
    
    # Kiểm tra cấu hình Celery
    celery_ok = check_celery_config()
    
    print("\n===== KẾT QUẢ KIỂM TRA =====\n")
    if packages_ok and redis_ok and celery_ok:
        print("✅ Tất cả các kiểm tra đều thành công! Hệ thống đã sẵn sàng để chạy Celery.")
        print("\nĐể khởi động toàn bộ hệ thống, chạy:")
        print("  python run_all.py")
    else:
        print("❌ Một số kiểm tra không thành công. Vui lòng khắc phục các vấn đề trên trước khi tiếp tục.")

if __name__ == "__main__":
    main()