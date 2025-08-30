#!/usr/bin/env python3
"""
Test script để kiểm tra export device với thông tin dung lượng
"""

import asyncio
import sys
import os

# Thêm đường dẫn để import
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

async def test_export():
    """Test export functionality"""
    try:
        from app.services.excel_service import ExcelService
        from app.dto.device_info_dto import DeviceInfoRead
        from app.dto.device_storage_dto import DeviceStorageRead
        from app.dto.material_dto import MaterialInfo
        from datetime import datetime
        import uuid
        
        # Tạo dữ liệu test
        test_device = DeviceInfoRead(
            id=uuid.uuid4(),
            model="iPhone 15 Pro",
            brand="Apple",
            release_date="2024",
            screen="6.1 inch OLED",
            chip_ram="A17 Pro, 8GB RAM",
            camera="48MP + 12MP + 12MP",
            battery="3274 mAh",
            connectivity_os="5G, iOS 17",
            color_english="Natural Titanium",
            dimensions_weight="146.7 x 71.5 x 8.25 mm, 187g",
            materials=[
                MaterialInfo(id=uuid.uuid4(), name="Titanium", description="Titanium alloy"),
                MaterialInfo(id=uuid.uuid4(), name="Glass", description="Ceramic Shield glass")
            ],
            device_storages=[
                DeviceStorageRead(id=uuid.uuid4(), device_info_id=uuid.uuid4(), capacity=128),
                DeviceStorageRead(id=uuid.uuid4(), device_info_id=uuid.uuid4(), capacity=256),
                DeviceStorageRead(id=uuid.uuid4(), device_info_id=uuid.uuid4(), capacity=512)
            ],
            sensors_health_features="Face ID, LiDAR Scanner",
            warranty="1 năm",
            created_at=datetime.now(),
            updated_at=datetime.now()
        )
        
        # Test export
        excel_data = await ExcelService.export_device_infos([test_device])
        
        print("✅ Export thành công!")
        print(f"Kích thước file: {len(excel_data)} bytes")
        
        # Lưu file để kiểm tra
        with open("test_export.xlsx", "wb") as f:
            f.write(excel_data)
        
        print("📁 File đã được lưu: test_export.xlsx")
        
    except Exception as e:
        print(f"❌ Lỗi: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_export()) 