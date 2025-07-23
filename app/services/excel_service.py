import pandas as pd
import io
import logging
import traceback
from typing import List, Dict, Any, Tuple, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.dto.user_device_dto import UserDeviceCreate, UserDeviceUpdate
from app.repositories.user_device_repository import UserDeviceRepository
from app.dto.user_device_dto import UserDeviceDetailRead
from app.dto.excel_dto import ImportResult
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
        Nếu file chứa product_code, sẽ cập nhật thiết bị hiện có thay vì tạo mới.
        Chỉ cập nhật thiết bị thuộc về người dùng hiện tại (dựa vào user_id từ token).
        
        Args:
            db: Database session
            file_content: Nội dung file Excel
            user_id: ID của người dùng thực hiện import (lấy từ token)
            
        Returns:
            Kết quả import bao gồm số lượng tạo mới và cập nhật
        """
        # Khởi tạo kết quả mặc định
        default_result = ImportResult(
            total=0,
            success=0,
            error=1,
            errors=[],
            updated_count=0,
            created_count=0
        )
        
        # Đọc file Excel
        try:
            df = pd.read_excel(io.BytesIO(file_content))
            
            # Kiểm tra file rỗng
            if df.empty:
                default_result.errors = ["File Excel không có dữ liệu"]
                return default_result
                
        except Exception as e:
            default_result.errors = [f"Lỗi đọc file Excel: {str(e)}"]
            return default_result
        
        # Kiểm tra các cột bắt buộc cho tất cả các trường hợp
        basic_required_columns = [
            "Tình trạng máy", "Loại máy", "Giá", "Tồn kho"
        ]
        
        # Kiểm tra các cột bắt buộc
        missing_columns = [col for col in basic_required_columns if col not in df.columns]
        if missing_columns:
            default_result.errors = [f"Thiếu các cột bắt buộc: {', '.join(missing_columns)}"]
            return default_result
        
        # Kiểm tra xem có cột product_code không
        has_product_code_column = "product_code" in df.columns
        
        # Kiểm tra định dạng dữ liệu
        invalid_rows = []
        for index, row in df.iterrows():
            row_num = index + 2  # +2 vì Excel bắt đầu từ 1 và có header
            
            # Kiểm tra giá trị Giá
            try:
                if not pd.isna(row["Giá"]):
                    float(row["Giá"])
            except (ValueError, TypeError):
                invalid_rows.append(f"Dòng {row_num}: Giá không phải là số hợp lệ")
            
            # Kiểm tra giá trị Tồn kho
            try:
                if not pd.isna(row["Tồn kho"]):
                    int(float(row["Tồn kho"]))
            except (ValueError, TypeError):
                invalid_rows.append(f"Dòng {row_num}: Tồn kho không phải là số hợp lệ")
        
        if invalid_rows:
            default_result.errors = invalid_rows
            return default_result
        
        # Xử lý từng dòng dữ liệu
        total = len(df)
        success = 0
        error = 0
        errors = []
        updated_count = 0
        created_count = 0
        
        # Repository
        user_device_repository = UserDeviceRepository
        
        for index, row in df.iterrows():
            try:
                # Lấy dòng hiện tại để hiển thị trong thông báo lỗi
                current_row = index + 2  # +2 vì Excel bắt đầu từ 1 và có header
                
                # Kiểm tra xem có product_code không và xử lý để đảm bảo tính nhất quán
                product_code = None
                if has_product_code_column and not pd.isna(row.get("product_code")):
                    product_code = str(row.get("product_code")).strip()
                    if not product_code:  # Nếu sau khi strip mà rỗng
                        product_code = None
                
                # Xác thực dữ liệu cơ bản
                price = 0
                inventory = 0
                
                # Đã kiểm tra ở trên, nhưng vẫn xử lý để đảm bảo an toàn
                if not pd.isna(row["Giá"]):
                    price = float(row["Giá"])
                
                if not pd.isna(row["Tồn kho"]):
                    inventory = int(float(row["Tồn kho"]))
                
                # Kiểm tra các trường bắt buộc
                device_condition = None
                device_type = None
                
                if not pd.isna(row["Tình trạng máy"]):
                    device_condition = str(row["Tình trạng máy"]).strip()
                
                if not pd.isna(row["Loại máy"]):
                    device_type = str(row["Loại máy"]).strip()
                
                if not device_condition or not device_type:
                    error += 1
                    errors.append(f"Lỗi ở dòng {current_row}: Thiếu thông tin bắt buộc (Tình trạng máy, Loại máy)")
                    continue
                
                if product_code:
                    # Tìm thiết bị hiện có dựa trên product_code và user_id từ token
                    existing_device = await user_device_repository.get_by_product_code_and_user_id(db, product_code, user_id)
                    
                    if existing_device:
                        # Cập nhật thiết bị hiện có - chỉ cập nhật các thông tin cơ bản
                        battery_condition = None
                        if not pd.isna(row.get("Tình trạng pin")):
                            battery_condition = str(row.get("Tình trạng pin")).strip()
                        
                        warranty = None
                        if not pd.isna(row.get("Bảo hành")):
                            warranty = str(row.get("Bảo hành")).strip()
                        
                        notes = None
                        if not pd.isna(row.get("Ghi chú")):
                            notes = str(row.get("Ghi chú")).strip()
                        
                        update_data = UserDeviceUpdate(
                            device_condition=device_condition,
                            device_type=device_type,
                            battery_condition=battery_condition,
                            price=price,
                            inventory=inventory,
                            warranty=warranty,
                            notes=notes
                            # Không cập nhật device_info_id, color_id, device_storage_id
                            # Không cập nhật user_id - luôn giữ nguyên user_id ban đầu
                        )
                        
                        await user_device_repository.update(db, existing_device.id, update_data)
                        updated_count += 1
                        success += 1
                        logging.info(f"Cập nhật thiết bị thành công: {product_code} (ID: {existing_device.id})")
                    else:
                        # Không tìm thấy thiết bị với product_code này và user_id hiện tại
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Không tìm thấy thiết bị với mã sản phẩm {product_code} thuộc người dùng hiện tại")
                        logging.warning(f"Không tìm thấy thiết bị: {product_code} cho user_id: {user_id}")
                else:
                    # Tạo thiết bị mới nếu có đủ thông tin tên
                    required_fields_for_new = ["Tên thiết bị", "Màu sắc", "Dung lượng"]
                    missing_fields = [field for field in required_fields_for_new if field not in row or pd.isna(row[field]) or not str(row[field]).strip()]
                    if missing_fields:
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Thiếu thông tin bắt buộc ({', '.join(missing_fields)}) để tạo thiết bị mới")
                        continue
                    # Lấy device_info_id từ tên thiết bị
                    device_name = str(row["Tên thiết bị"]).strip()
                    device_info = await DeviceInfoRepository.get_by_model(db, device_name)
                    if not device_info:
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Không tìm thấy thiết bị với tên '{device_name}'")
                        continue
                    device_info_id = device_info.id
                    # Lấy color_id từ tên màu sắc
                    color_name = str(row["Màu sắc"]).strip()
                    color = await ColorRepository.get_by_name(db, color_name, None)
                    if not color:
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Không tìm thấy màu sắc với tên '{color_name}'")
                        continue
                    color_id = color.id
                    # Lấy device_storage_id từ tên dung lượng (ví dụ: '256GB' -> 256)
                    storage_name = str(row["Dung lượng"]).strip()
                    try:
                        # Lấy số đầu tiên trong tên dung lượng (ví dụ: '256GB' -> 256)
                        import re
                        match = re.search(r"(\d+)", storage_name)
                        if not match:
                            raise ValueError
                        capacity = int(match.group(1))
                    except Exception:
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Dung lượng không hợp lệ '{storage_name}' (phải chứa số dung lượng)")
                        continue
                    from app.repositories.device_storage_repository import DeviceStorageRepository
                    device_storage = await DeviceStorageRepository.get_by_device_info_id_and_capacity(db, device_info_id, capacity)
                    if not device_storage:
                        error += 1
                        errors.append(f"Lỗi ở dòng {current_row}: Không tìm thấy dung lượng '{storage_name}' cho thiết bị '{device_name}'")
                        continue
                    device_storage_id = device_storage.id
                    # Xử lý các trường còn lại
                    battery_condition = None
                    if not pd.isna(row.get("Tình trạng pin")):
                        battery_condition = str(row.get("Tình trạng pin")).strip()
                    warranty = None
                    if not pd.isna(row.get("Bảo hành")):
                        warranty = str(row.get("Bảo hành")).strip()
                    notes = None
                    if not pd.isna(row.get("Ghi chú")):
                        notes = str(row.get("Ghi chú")).strip()
                    # Tạo đối tượng UserDeviceCreate từ dữ liệu Excel
                    device_data = UserDeviceCreate(
                        user_id=user_id,  # Luôn sử dụng user_id từ token
                        device_info_id=device_info_id,
                        color_id=color_id,
                        device_storage_id=device_storage_id,
                        warranty=warranty,
                        device_condition=device_condition,
                        device_type=device_type,
                        battery_condition=battery_condition,
                        price=price,
                        inventory=inventory,
                        notes=notes,
                        product_code=product_code  # Có thể None, sẽ được tạo tự động
                    )
                    try:
                        # Tạo thiết bị người dùng mới
                        new_device = await user_device_repository.create(db, device_data)
                        created_count += 1
                        success += 1
                        logging.info(f"Tạo thiết bị mới thành công: ID={new_device.id}")
                    except Exception as create_error:
                        error += 1
                        error_message = f"Lỗi ở dòng {current_row} khi tạo thiết bị mới: {str(create_error)}"
                        errors.append(error_message)
                        logging.error(error_message)
                        logging.error(f"Chi tiết: {traceback.format_exc()}")
                
            except Exception as e:
                error += 1
                error_message = f"Lỗi ở dòng {index + 2}: {str(e)}"
                errors.append(error_message)
                # Ghi log chi tiết hơn để debug
                logging.error(error_message)
                logging.error(f"Row data: {row.to_dict() if hasattr(row, 'to_dict') else row}")
                logging.error(traceback.format_exc())
        
        return ImportResult(
            total=total,
            success=success,
            error=error,
            errors=errors,
            updated_count=updated_count,
            created_count=created_count
        )
    
    @staticmethod
    async def export_user_devices(db: AsyncSession, user_devices: List[UserDeviceDetailRead]) -> bytes:
        """
        Xuất danh sách thiết bị người dùng ra file Excel.
        File xuất ra sẽ bao gồm product_code để có thể sử dụng cho việc cập nhật thiết bị.
        Các ID nội bộ khác được loại bỏ để tránh việc sửa đổi dữ liệu quan trọng.
        
        Args:
            db: Database session
            user_devices: Danh sách thiết bị người dùng cần xuất
            
        Returns:
            Nội dung file Excel dưới dạng bytes
        """
        # Tạo DataFrame từ danh sách thiết bị
        data = []
        for device in user_devices:
            data.append({
                # Trường dùng cho import/update - Bắt buộc
                "product_code": device.product_code,  # Dùng để cập nhật thiết bị hiện có
                
                # Thông tin hiển thị cho người dùng
                # "Mã sản phẩm": device.product_code,
                "Tên thiết bị": device.device_info.model,
                "Màu sắc": device.color.name,
                "Dung lượng": device.device_storage.capacity if device.device_storage else None,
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
            
            # Định dạng cho tiêu đề hướng dẫn
            header_format = workbook.add_format({
                'bold': True,
                'font_size': 12,
                'bg_color': '#D9EAD3',
                'border': 1
            })
            
            # Định dạng cho nội dung
            content_format = workbook.add_format({
                'text_wrap': True,
                'valign': 'top'
            })
            
            # Thêm hướng dẫn sử dụng chi tiết về product_code
            last_col = len(df.columns)
            worksheet.write(0, last_col + 1, "HƯỚNG DẪN SỬ DỤNG PRODUCT_CODE:", header_format)
            worksheet.write(1, last_col + 1, "1. Cột 'product_code' dùng để cập nhật thiết bị hiện có", content_format)
            worksheet.write(2, last_col + 1, "2. Khi import lại, hệ thống sẽ tìm thiết bị dựa vào product_code", content_format)
            worksheet.write(3, last_col + 1, "3. Chỉ có thể cập nhật thiết bị thuộc về người dùng hiện tại", content_format)
            worksheet.write(4, last_col + 1, "4. Không thay đổi giá trị product_code để tránh lỗi khi import", content_format)
            worksheet.write(5, last_col + 1, "5. Nếu muốn tạo thiết bị mới, hãy để trống product_code", content_format)
            worksheet.write(6, last_col + 1, "6. Khi cập nhật, chỉ các trường device_condition, device_type, battery_condition, price, inventory, warranty và notes được cập nhật", content_format)
            
            # Điều chỉnh độ rộng cột hướng dẫn
            worksheet.set_column(last_col + 1, last_col + 1, 60)
            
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
            "product_code": [""],  # Thêm trường product_code để cập nhật thiết bị hiện có
            "device_info_id": [""],
            "color_id": [""],
            "device_storage_id": [""],
            "Tình trạng máy": [""],
            "Loại máy": [""],
            "Tình trạng pin": [""],
            "Giá": [""],
            "Tồn kho": [0],
            "Bảo hành": [""],
            "Ghi chú": [""]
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
            
            # Định dạng cho tiêu đề
            header_format = workbook.add_format({
                'bold': True,
                'font_size': 12,
                'bg_color': '#D9EAD3',
                'border': 1
            })
            
            # Định dạng cho nội dung
            content_format = workbook.add_format({
                'text_wrap': True,
                'valign': 'top'
            })
            
            # Định dạng cho tiêu đề phụ
            subheader_format = workbook.add_format({
                'bold': True,
                'font_size': 11,
                'bg_color': '#E6F4EA'
            })
            
            # Thêm chú thích
            note_col = len(df_template.columns) + 1
            worksheet.write(0, note_col, "HƯỚNG DẪN SỬ DỤNG TEMPLATE", header_format)
            
            # Phần 1: Cập nhật thiết bị hiện có
            row = 2
            worksheet.write(row, note_col, "1. CÁCH CẬP NHẬT THIẾT BỊ HIỆN CÓ:", subheader_format)
            row += 1
            worksheet.write(row, note_col, "- Điền product_code của thiết bị cần cập nhật", content_format)
            row += 1
            worksheet.write(row, note_col, "- Chỉ cập nhật được thiết bị thuộc về tài khoản của bạn", content_format)
            row += 1
            worksheet.write(row, note_col, "- Các trường ID (device_info_id, color_id, device_storage_id) sẽ không được cập nhật", content_format)
            row += 2
            
            # Phần 2: Tạo thiết bị mới
            worksheet.write(row, note_col, "2. CÁCH TẠO THIẾT BỊ MỚI:", subheader_format)
            row += 1
            worksheet.write(row, note_col, "- Để trống product_code", content_format)
            row += 1
            worksheet.write(row, note_col, "- Bắt buộc điền đầy đủ: device_info_id, color_id, device_storage_id", content_format)
            row += 1
            worksheet.write(row, note_col, "- Thiết bị mới sẽ tự động được gán cho tài khoản của bạn", content_format)
            row += 2
            
            # Phần 3: Mô tả các trường
            worksheet.write(row, note_col, "3. MÔ TẢ CÁC TRƯỜNG:", subheader_format)
            row += 1
            worksheet.write(row, note_col, "- product_code: Mã sản phẩm (dùng để cập nhật thiết bị hiện có)", content_format)
            row += 1
            worksheet.write(row, note_col, "- device_info_id: ID của thiết bị (xem sheet Thiết bị)", content_format)
            row += 1
            worksheet.write(row, note_col, "- color_id: ID của màu sắc (xem sheet Màu sắc)", content_format)
            row += 1
            worksheet.write(row, note_col, "- device_storage_id: ID của dung lượng (xem sheet Dung lượng)", content_format)
            row += 1
            worksheet.write(row, note_col, "- device_condition: Tình trạng máy (ví dụ: Mới, Đã qua sử dụng)", content_format)
            row += 1
            worksheet.write(row, note_col, "- device_type: Loại máy (ví dụ: Mới, Cũ)", content_format)
            row += 1
            worksheet.write(row, note_col, "- battery_condition: Tình trạng pin (ví dụ: 100%, 90%)", content_format)
            row += 1
            worksheet.write(row, note_col, "- price: Giá (số)", content_format)
            row += 1
            worksheet.write(row, note_col, "- inventory: Tồn kho (số)", content_format)
            row += 1
            worksheet.write(row, note_col, "- warranty: Thông tin bảo hành", content_format)
            row += 1
            worksheet.write(row, note_col, "- notes: Ghi chú", content_format)
            
            # Điều chỉnh độ rộng cột chú thích
            worksheet.set_column(note_col, note_col, 60)
        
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