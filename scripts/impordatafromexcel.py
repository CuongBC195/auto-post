import asyncio
import sys
import os
import uuid
from datetime import datetime

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Thêm đường dẫn gốc dự án
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database.database import engine
from app.models.device_info import DeviceInfo


async def import_device_info():
    """Import dữ liệu iPhone vào bảng device_info."""

    file_path = os.path.join(os.path.dirname(__file__), '..', 'iPhone.xlsm')
    df = pd.read_excel(file_path)

    # ✅ Làm sạch cột
    df.columns = [
        col.strip().lower()
        .replace(" ", "_")
        .replace("→", "_")
        for col in df.columns
    ]

    # ✅ Thêm trường brand (mặc định apple)
    df["brand"] = "apple"

    async with AsyncSession(engine) as session:
        async with session.begin():
            for _, row in df.iterrows():
                model = row.get("model")
                if not model:
                    continue

                result = await session.execute(
                    select(DeviceInfo).where(DeviceInfo.model == model)
                )
                if result.scalars().first():
                    continue

                device = DeviceInfo(
                    id=uuid.uuid4(),
                    model=model,
                    release_date=row.get("ra_mat"),
                    screen=row.get("man_hình"),
                    chip_ram=row.get("chip_/_ram"),
                    camera=row.get("camera_sau___truoc"),
                    battery=(row.get("pin_(mah)") or "").replace(" ", ""),
                    connectivity_os=row.get("ket_noi_/_hđh"),
                    color_english=row.get("mau_sac_tieng_anh"),
                    dimensions_weight=row.get("kich_thuoc_/_trong_luong"),
                    warranty=row.get("bao_hanh"),
                    brand=row.get("brand"),  # ✅ Thêm trường brand ở đây
                    user_id=None,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                session.add(device)

        await session.commit()
        print("✅ Import device_info hoàn tất!")


async def main():
    await import_device_info()


if __name__ == "__main__":
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
