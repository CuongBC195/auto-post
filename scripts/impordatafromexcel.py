import asyncio
import sys
import os
import uuid
from datetime import datetime
import tkinter as tk
from tkinter import filedialog

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

# Thêm đường dẫn gốc dự án
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database.database import engine
from app.models.device_info import DeviceInfo


async def import_device_info(file_path, sheet_name, brand_name):
    """Import dữ liệu thiết bị vào bảng device_info."""

    df = pd.read_excel(file_path, sheet_name=sheet_name)

    # ✅ Làm sạch cột
    df.columns = [
        col.strip().lower()
        .replace(" ", "_")
        .replace("→", "_")
        for col in df.columns
    ]

    # ✅ Thêm trường brand từ người dùng
    df["brand"] = brand_name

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

                release_date_val = row.get("ra_mat")
                device = DeviceInfo(
                    id=uuid.uuid4(),
                    model=model,
                    release_date=release_date_val.strftime('%Y-%m-%d') if pd.notna(release_date_val) else None,
                    screen=row.get("man_hình"),
                    chip_ram=row.get("chip_/_ram"),
                    camera=row.get("camera_sau___truoc"),
                    battery=str(row.get("pin_(mah)")).replace(" ", "") if pd.notna(row.get("pin_(mah)")) else "",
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
        print(f"✅ Import dữ liệu từ sheet '{sheet_name}' hoàn tất!")


async def main():
    root = tk.Tk()
    root.withdraw()

    file_path = filedialog.askopenfilename(
        title="Chọn file Excel",
        filetypes=(("Excel files", "*.xlsx *.xlsm"), ("All files", "*.*"))
    )

    if not file_path:
        print("❌ Đã hủy thao tác.")
        return

    try:
        xls = pd.ExcelFile(file_path)
        sheet_names = xls.sheet_names

        if not sheet_names:
            print("File Excel này không có sheet nào.")
            return

        print("\nCác sheet có trong file:")
        for i, name in enumerate(sheet_names):
            print(f"  {i + 1}. {name}")
        print("  all. Chọn tất cả")

        selected_sheets = []
        while not selected_sheets:
            try:
                choice_str = input(f"\n➡️ Vui lòng chọn các sheet để import (ví dụ: 1,3,5 hoặc 'all'): ")
                if choice_str.strip().lower() == 'all':
                    selected_sheets = sheet_names
                    break

                choices = [int(c.strip()) for c in choice_str.split(',')]

                invalid_choices = [c for c in choices if not (1 <= c <= len(sheet_names))]
                if invalid_choices:
                    print(f"❗️ Lựa chọn không hợp lệ: {invalid_choices}. Vui lòng chọn số từ 1 đến {len(sheet_names)}.")
                    continue
                
                unique_choices = sorted(list(set(choices)))
                selected_sheets = [sheet_names[c - 1] for c in unique_choices]

            except ValueError:
                print("❗️ Lựa chọn không hợp lệ. Vui lòng nhập số, cách nhau bằng dấu phẩy, hoặc 'all'.")

        if not selected_sheets:
            print("❌ Không có sheet nào được chọn. Thao tác đã hủy.")
            return

        brands_for_sheets = {}
        for sheet_name in selected_sheets:
            brand_name = ""
            while not brand_name:
                brand_name = input(f"➡️  Vui lòng nhập tên thương hiệu cho sheet '{sheet_name}': ").strip()
                if not brand_name:
                    print("❗️ Tên thương hiệu không được để trống.")
            brands_for_sheets[sheet_name] = brand_name

        for sheet_name, brand_name in brands_for_sheets.items():
            print(f"\n🚀 Bắt đầu import từ sheet: '{sheet_name}' với thương hiệu '{brand_name}'...")
            await import_device_info(file_path, sheet_name, brand_name)

    except Exception as e:
        print(f"Có lỗi xảy ra: {e}")


if __name__ == "__main__":
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
