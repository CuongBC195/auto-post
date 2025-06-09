#!/usr/bin/env python
import asyncpg
import asyncio
import os
import sys
from dotenv import load_dotenv
load_dotenv()

# Thêm thư mục gốc của dự án vào sys.path để import các module
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.configs.settings import settings

async def create_database():
    # Lấy thông tin kết nối từ DATABASE_URL
    # Chuyển đổi từ postgresql+asyncpg://user:pass@host:port/dbname sang postgresql://user:pass@host:port
    db_url = os.getenv("DATABASE_URL", settings.DATABASE_URL)
    
    # # Xử lý các thành phần của URL
    if db_url.startswith('postgresql+asyncpg://'):
        db_url = db_url.replace('postgresql+asyncpg://', 'postgresql://')
    
    # Loại bỏ tên database
    conn_str = db_url.rsplit('/', 1)[0]
    
    try:
        # Kết nối tới PostgreSQL server
        conn = await asyncpg.connect(conn_str)
        
        # Kiểm tra xem database đã tồn tại chưa
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = 'dangbaitudong'"
        )
        
        if not exists:
            print("Đang tạo database 'dangbaitudong'...")
            # Tạo database mới
            await conn.execute("CREATE DATABASE dangbaitudong")
            print("Đã tạo database 'dangbaitudong' thành công!")
        else:
            print("Database 'dangbaitudong' đã tồn tại.")
        
        # Đóng kết nối
        await conn.close()
        return True
    
    except Exception as e:
        print(f"Lỗi khi tạo database: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(create_database())
