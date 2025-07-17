import pandas as pd
import io
from typing import List, Dict, Any, Tuple
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.dto.excel_dto import UserDeviceExcelImport, ImportResult
from app.dto.user_device_dto import UserDeviceCreate, UserDeviceDetailRead
from app.services.user_device_service import UserDeviceService
from app.repositories.device_info_repository import DeviceInfoRepository
from app.repositories.color_repository import ColorRepository
from app.repositories.device_storage_repository import DeviceStorageRepository
from app.repositories.user_repository import UserRepository


class ExcelService:
    """
    Service xử lý các thao tác liên quan đến import/export Excel.
    """
    
    @staticmethod
    async def import_user_devices(db: AsyncSession, file_content: bytes, user_id: uuid.UUID) -> ImportResult:
        """
        Import danh sách thiết bị người dùng từ file Excel.
        
        Args:
            db: Database session
            file_content: Nội dung file Excel
            user_id: ID của người dùng thực hiện import
            
        Returns:
            Kết quả import
        """
        # Đọc file Excel
        try:
            df = pd.read_excel(io.BytesIO(file_content))
        except Exception as e:
            return ImportResult(
                total_records=0,
                success_count=0,
                error_count=1,
                errors=[f"Lỗi đọc file Excel: {str(e)}"]
            )
        
        # Kiểm tra các cột bắt buộc
        required_columns = [
            "device_info_id", "color_id", "storage_id", "device_condition", 
            "device_type", "price"
        ]
        
        missing_columns = [col for col in required_columns if col not in df.columns]
        if missing_columns:
            return ImportResult(
                total_records=0,
                success_count=0,
                error_count=1,
                errors=[f"Thiếu các cột bắt buộc: {', '.join(missing_columns)}"]
            )
        
        # Xử lý từng dòng dữ liệu
        total_records = len(df)
        success_count = 0
        error_count = 0
        errors = []
        
        for index, row in df.iterrows():
            try:
                # Tạo đối tượng UserDeviceCreate từ dữ liệu Excel
                device_data = UserDeviceCreate(
                    user_id=user_id,
                    device_info_id=uuid.UUID(str(row["device_info_id"])),
                    color_id=uuid.UUID(str(row["color_id"])),
                    storage_id=uuid.UUID(str(row["storage_id"])),
                    warranty=row.get("warranty"),
                    device_condition=row["device_condition"],
                    device_type=row["device_type"],
                    battery_condition=row.get("battery_condition"),
                    price=float(row["price"]),
                    inventory=int(row.get("inventory", 0)),
                    notes=row.get("notes")
                )
                
                # Tạo thiết bị người dùng mới
                await UserDeviceService.create_user_device(db, device_data)
                success_count += 1
                
            except Exception as e:
                error_count += 1
                errors.append(f"Lỗi ở dòng {index + 2}: {str(e)}")
        
        return ImportResult(
            total_records=total_records,
            success_count=success_count,
            error_count=error_count,
            errors=errors
        )
    
    @staticmethod
    async def export_user_devices(db: AsyncSession, user_devices: List[UserDeviceDetailRead]) -> bytes:
        """
        Export danh sách thiết bị người dùng ra file Excel.
        
        Args:
            db: Database session
            user_devices: Danh sách thiết bị người dùng
            
        Returns:
            Nội dung file Excel dưới dạng bytes
        """
        # Tạo DataFrame từ danh sách thiết bị
        data = []
        for device in user_devices:
            data.append({
                "ID": str(device.id),
                "Tên thiết bị": device.device_info.name,
                "Màu sắc": device.color.name,
                "Dung lượng": device.storage.name,
                "Tình trạng máy": device.device_condition,
                "Loại máy": device.device_type,
                "Tình trạng pin": device.battery_condition,
                "Giá": device.price,
                "Tồn kho": device.inventory,
                "Bảo hành": device.warranty,
                "Ghi chú": device.notes,
                "Ngày tạo": device.created_at,
                "Ngày cập nhật": device.updated_at
            })
        
        df = pd.DataFrame(data)
        
        # Tạo file Excel
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name="Thiết bị người dùng", index=False)
            
            # Định dạng cột
            workbook = writer.book
            worksheet = writer.sheets["Thiết bị người dùng"]
            
            # Định dạng tiền tệ cho cột giá
            money_format = workbook.add_format({'num_format': '#,##0 ₫'})
            worksheet.set_column('H:H', 15, money_format)  # Cột H là cột Giá
            
            # Định dạng ngày tháng
            date_format = workbook.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
            worksheet.set_column('L:M', 20, date_format)  # Cột L và M là cột ngày tạo và ngày cập nhật
            
            # Điều chỉnh độ rộng cột
            for i, col in enumerate(df.columns):
                column_width = max(df[col].astype(str).map(len).max(), len(col)) + 2
                worksheet.set_column(i, i, column_width)
        
        # Lấy nội dung file Excel
        output.seek(0)
        return output.getvalue()
    
    @staticmethod
    async def generate_template(db: AsyncSession) -> Tuple[bytes, Dict[str, List[Dict[str, Any]]]]:
        """
        Tạo file mẫu Excel để import thiết bị người dùng.
        
        Args:
            db: Database session
            
        Returns:
            Tuple chứa nội dung file Excel dưới dạng bytes và từ điển chứa dữ liệu tham khảo
        """
        # Lấy danh sách thiết bị, màu sắc, dung lượng để tham khảo
        device_infos = await DeviceInfoRepository.get_all(db)
        colors = await ColorRepository.get_all(db)
        storages = await DeviceStorageRepository.get_all(db)
        users = await UserRepository.get_all(db)
        
        # Tạo DataFrame cho template
        template_data = {
            "device_info_id": [""],
            "color_id": [""],
            "storage_id": [""],
            "device_condition": [""],
            "device_type": [""],
            "battery_condition": [""],
            "price": [""],
            "inventory": [0],
            "warranty": [""],
            "notes": [""]
        }
        
        df_template = pd.DataFrame(template_data)
        
        # Tạo DataFrame cho dữ liệu tham khảo
        df_device_infos = pd.DataFrame([
            {"id": str(device.id), "name": device.name, "brand": device.brand}
            for device in device_infos
        ])
        
        df_colors = pd.DataFrame([
            {"id": str(color.id), "name": color.name}
            for color in colors
        ])
        
        df_storages = pd.DataFrame([
            {"id": str(storage.id), "name": storage.name}
            for storage in storages
        ])
        
        df_users = pd.DataFrame([
            {"id": str(user.id), "email": user.email, "full_name": user.full_name}
            for user in users
        ])
        
        # Tạo file Excel
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df_template.to_excel(writer, sheet_name="Template", index=False)
            df_device_infos.to_excel(writer, sheet_name="Thiết bị", index=False)
            df_colors.to_excel(writer, sheet_name="Màu sắc", index=False)
            df_storages.to_excel(writer, sheet_name="Dung lượng", index=False)
            df_users.to_excel(writer, sheet_name="Người dùng", index=False)
            
            # Định dạng cột
            workbook = writer.book
            worksheet = writer.sheets["Template"]
            
            # Điều chỉnh độ rộng cột
            for i, col in enumerate(df_template.columns):
                column_width = max(len(col) + 2, 15)
                worksheet.set_column(i, i, column_width)
            
            # Thêm chú thích
            worksheet.write(0, len(df_template.columns) + 1, "Chú thích:")
            worksheet.write(1, len(df_template.columns) + 1, "- device_info_id: ID của thiết bị (xem sheet Thiết bị)")
            worksheet.write(2, len(df_template.columns) + 1, "- color_id: ID của màu sắc (xem sheet Màu sắc)")
            worksheet.write(3, len(df_template.columns) + 1, "- storage_id: ID của dung lượng (xem sheet Dung lượng)")
            worksheet.write(4, len(df_template.columns) + 1, "- device_condition: Tình trạng máy (ví dụ: Mới, Đã qua sử dụng)")
            worksheet.write(5, len(df_template.columns) + 1, "- device_type: Loại máy (ví dụ: Mới, Cũ)")
            worksheet.write(6, len(df_template.columns) + 1, "- battery_condition: Tình trạng pin (ví dụ: 100%, 90%)")
            worksheet.write(7, len(df_template.columns) + 1, "- price: Giá (số)")
            worksheet.write(8, len(df_template.columns) + 1, "- inventory: Tồn kho (số)")
            worksheet.write(9, len(df_template.columns) + 1, "- warranty: Thông tin bảo hành")
            worksheet.write(10, len(df_template.columns) + 1, "- notes: Ghi chú")
        
        # Lấy nội dung file Excel
        output.seek(0)
        
        # Tạo từ điển chứa dữ liệu tham khảo
        reference_data = {
            "device_infos": [{
                "id": str(device.id),
                "name": device.name,
                "brand": device.brand
            } for device in device_infos],
            "colors": [{
                "id": str(color.id),
                "name": color.name
            } for color in colors],
            "storages": [{
                "id": str(storage.id),
                "name": storage.name
            } for storage in storages],
            "users": [{
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name
            } for user in users]
        }
        
        return output.getvalue(), reference_data