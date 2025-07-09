import os
import sys
import subprocess
import time
import signal
import atexit

"""
File này giúp khởi động tất cả các thành phần của ứng dụng:
- FastAPI server
- Celery worker
- Celery beat
- Flower (tùy chọn)

Cách sử dụng:
    python run_all.py [--with-flower]
"""

processes = []

def cleanup():
    print("\nĐang dừng tất cả các tiến trình...")
    for p in processes:
        if p.poll() is None:  # Nếu tiến trình vẫn đang chạy
            try:
                if sys.platform == 'win32':
                    p.send_signal(signal.CTRL_C_EVENT)
                else:
                    p.terminate()
                p.wait(timeout=5)
            except:
                try:
                    p.kill()
                except:
                    pass
    print("Đã dừng tất cả các tiến trình.")

# Đăng ký cleanup khi thoát
atexit.register(cleanup)

def run_command(command, name):
    print(f"Đang khởi động {name}...")
    if sys.platform == 'win32':
        process = subprocess.Popen(command, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        process = subprocess.Popen(command)
    processes.append(process)
    return process

def main():
    with_flower = "--with-flower" in sys.argv

    try:
        # 👉 Celery Worker (Debug mode)
        worker_process = run_command([
            sys.executable, "-m", "celery",
            "-A", "app",
            "worker",
            "--loglevel=DEBUG",    # ⬅ Debug mode
            "--pool=solo",         # ⬅ Bắt buộc với Windows nếu debug
            "--concurrency=1"
        ], "Celery worker")

        # Nếu muốn chạy bình thường, thay bằng:
        # "worker", "--loglevel=INFO"

        time.sleep(2)

        # 👉 Celery Beat (Debug mode)
        beat_process = run_command([
            sys.executable, "-m", "celery",
            "-A", "app",
            "beat",
            "--loglevel=DEBUG"     # ⬅ Debug mode
        ], "Celery beat")

        # Nếu muốn chạy bình thường:
        # "--loglevel=INFO"

        time.sleep(1)

        # 👉 Flower (nếu bật)
        if with_flower:
            flower_process = run_command([
                sys.executable, "-m", "celery",
                "-A", "app",
                "flower",
                "--port=5555",
                "--loglevel=DEBUG"   # ⬅ Debug mode
            ], "Flower")
            # Muốn chạy bình thường: "--loglevel=INFO"
            time.sleep(1)

        # 👉 FastAPI server với reload + debug
        api_process = run_command([
            "uvicorn",
            "main:app",
            "--host", "0.0.0.0",
            "--port", "8000",
            "--reload",              # ⬅ Tự động reload khi code thay đổi
            "--log-level", "debug"   # ⬅ Log chi tiết
        ], "FastAPI server")

        # Muốn production mode:
        # ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]

        print("\n🔥 Tất cả các dịch vụ đã được khởi động ở CHẾ ĐỘ DEBUG!")
        print("💡 Nhấn Ctrl+C để dừng tất cả.")

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nĐã nhận tín hiệu dừng từ người dùng.")
    finally:
        cleanup()

if __name__ == "__main__":
    main()
#python run_all.py --with-flower