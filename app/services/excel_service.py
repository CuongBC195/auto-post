import pandas as pd
import io
import logging
import traceback
from typing import List, Dict, Any, Optional
import uuid
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import BackgroundTasks

from app.dto.user_device_dto import UserDeviceCreate, UserDeviceUpdate
from app.repositories.user_device_repository import UserDeviceRepository
from app.repositories.brand_repository import BrandRepository
from app.dto.user_device_dto import UserDeviceDetailRead
from app.dto.excel_dto import ImportResult
from app.dto.brand_dto import BrandCreate, BrandUpdate, BrandRead
from app.repositories.device_info_repository import DeviceInfoRepository
from app.repositories.color_repository import ColorRepository
from app.repositories.device_storage_repository import DeviceStorageRepository
from app.repositories.user_repository import UserRepository
from app.repositories.service_repository import ServiceRepository
from app.models.service import Service as ServiceModel
from app.models.brand import Brand
from app.models.device_brand import DeviceBrand
from app.repositories.device_brand_repository import DeviceBrandRepository
from app.services.chatbot_service import ChatbotService


def safe_str(val):
    return None if pd.isna(val) else str(val).strip() or None

class ExcelService:
    """
    Service xử lý các thao tác liên quan đến import/export Excel.
    """

    @staticmethod
    async def import_user_devices(db: AsyncSession, file_content: bytes, user_id: uuid.UUID, background_tasks: BackgroundTasks) -> ImportResult:
        default_result = ImportResult(total=0, success=0, error=1, errors=[], updated_count=0, created_count=0)
        try:
            df = pd.read_excel(io.BytesIO(file_content))
            if df.empty:
                default_result.errors = ["File Excel không có dữ liệu"]
                return default_result
        except Exception as e:
            default_result.errors = [f"Lỗi đọc file Excel: {str(e)}"]
            return default_result

        # Chỉ kiểm tra các trường mã sản phẩm, tên thiết bị, màu sắc, dung lượng
        # Cho phép cả "product_code" và "Mã sản phẩm"
        product_code_column = None
        if "product_code" in df.columns:
            product_code_column = "product_code"
        elif "Mã sản phẩm" in df.columns:
            product_code_column = "Mã sản phẩm"

        total = len(df)
        success = error = updated_count = created_count = 0
        errors = []

        user_device_repository = UserDeviceRepository

        for index, row in df.iterrows():
            try:
                current_row = index + 2  # Dòng thực tế trong Excel

                # Nếu tất cả các trường bắt buộc đều trống thì bỏ qua dòng này
                required_fields = []
                if product_code_column:
                    required_fields.append(product_code_column)
                required_fields += ["Tên thiết bị", "Màu sắc", "Dung lượng"]
                if all((field not in row or pd.isna(row[field]) or not str(row[field]).strip()) for field in required_fields):
                    continue

                # Define product_code at the beginning of the loop
                product_code = None
                if product_code_column and not pd.isna(row.get(product_code_column)):
                    product_code = str(row.get(product_code_column)).strip() or None

                # Kiểm tra trùng lặp cho các dòng không có mã sản phẩm
                if not product_code:
                    device_name = safe_str(row.get("Tên thiết bị"))
                    color_name = safe_str(row.get("Màu sắc"))
                    dung_luong_str = safe_str(row.get("Dung lượng"))
                    price = float(row["Giá"]) if "Giá" in row and not pd.isna(row["Giá"]) else 0
                    device_type = safe_str(row.get("Loại máy")) or "Mới"
                    device_condition = safe_str(row.get("Tình trạng máy")) or "Cũ"
                    battery_condition = safe_str(row.get("Tình trạng pin"))
                    warranty = safe_str(row.get("Bảo hành"))

                    if device_name and color_name and dung_luong_str:
                        device_info = await DeviceInfoRepository.get_by_model(db, device_name)
                        color = await ColorRepository.get_by_name(db, color_name, None)
                        
                        import re
                        match = re.search(r"(\d+)", dung_luong_str)
                        capacity = int(match.group(1)) if match else None
                        device_storage = await DeviceStorageRepository.get_by_device_info_id_and_capacity(db, device_info.id, capacity) if device_info and capacity is not None else None

                        if device_info and color and device_storage:
                            duplicate_device = await user_device_repository.find_duplicate(
                                db, user_id, device_info.id, color.id, device_storage.id,
                                price, device_type, device_condition, battery_condition, warranty
                            )
                            if duplicate_device:
                                error += 1
                                errors.append(f"Dòng {current_row}: Thiết bị đã tồn tại với mã sản phẩm {duplicate_device.product_code}")
                                continue
    
                # Không kiểm tra hợp lệ các trường còn lại
                price = float(row["Giá"]) if "Giá" in row and not pd.isna(row["Giá"]) else 0
                inventory = int(float(row["Tồn kho"])) if "Tồn kho" in row and not pd.isna(row["Tồn kho"]) else 0
                device_condition = str(row["Tình trạng máy"]).strip() if "Tình trạng máy" in row and not pd.isna(row["Tình trạng máy"]) else "Cũ"  # Default to "Cũ" if not provided
                device_type = str(row["Loại máy"]).strip() if "Loại máy" in row and not pd.isna(row["Loại máy"]) else "Mới"  # Default to "Mới" if not provided

                if product_code:
                    existing_device = await user_device_repository.get_by_product_code_and_user_id(db, product_code, user_id)
                    if existing_device:
                        # Only include fields in the update if they have valid values
                        update_fields = {}
                        
                        # For device_condition, only update if we have a valid value
                        # Otherwise, preserve the existing value to avoid NOT NULL constraint violation
                        if device_condition is not None:
                            update_fields['device_condition'] = device_condition
                        
                        if device_type is not None:
                            update_fields['device_type'] = device_type
                            
                        battery_condition = safe_str(row.get("Tình trạng pin"))
                        if battery_condition is not None:
                            update_fields['battery_condition'] = battery_condition
                        
                        update_fields['price'] = price
                        update_fields['inventory'] = inventory
                        
                        warranty = safe_str(row.get("Bảo hành"))
                        if warranty is not None:
                            update_fields['warranty'] = warranty
                            
                        notes = safe_str(row.get("Ghi chú"))
                        if notes is not None:
                            update_fields['notes'] = notes
                        
                        update_data = UserDeviceUpdate(**update_fields)
                        await user_device_repository.update(db, existing_device.id, update_data)
                        updated_count += 1
                        success += 1
                    else:
                        error += 1
                        errors.append(f"Dòng {current_row}: Không tìm thấy thiết bị với mã sản phẩm '{product_code}' thuộc người dùng hiện tại")
                else:
                    # Kiểm tra từng trường bắt buộc và báo lỗi chi tiết
                    has_error = False
                    # Tên thiết bị
                    if "Tên thiết bị" not in row or pd.isna(row["Tên thiết bị"]) or not str(row["Tên thiết bị"]).strip():
                        error += 1
                        errors.append(f"Dòng {current_row}: Thiếu trường 'Tên thiết bị'")
                        has_error = True
                    # Màu sắc
                    if "Màu sắc" not in row or pd.isna(row["Màu sắc"]) or not str(row["Màu sắc"]).strip():
                        error += 1
                        errors.append(f"Dòng {current_row}: Thiếu trường 'Màu sắc'")
                        has_error = True
                    # Dung lượng
                    if "Dung lượng" not in row or pd.isna(row["Dung lượng"]) or not str(row["Dung lượng"]).strip():
                        error += 1
                        errors.append(f"Dòng {current_row}: Thiếu trường 'Dung lượng'")
                        has_error = True
                    if has_error:
                        continue
                    device_name = str(row["Tên thiết bị"]).strip()
                    device_info = await DeviceInfoRepository.get_by_model(db, device_name)
                    if not device_info:
                        error += 1
                        errors.append(f"Dòng {current_row}: Không tìm thấy thiết bị '{device_name}'")
                        continue
                    color_name = str(row["Màu sắc"]).strip()
                    color = await ColorRepository.get_by_name(db, color_name, None)
                    if not color:
                        error += 1
                        errors.append(f"Dòng {current_row}: Không tìm thấy màu sắc '{color_name}'")
                        continue
                    import re
                    dung_luong_str = str(row["Dung lượng"])
                    match = re.search(r"(\d+)", dung_luong_str)
                    if not match:
                        error += 1
                        errors.append(f"Dòng {current_row}: Dung lượng không hợp lệ '{dung_luong_str}'")
                        continue
                    capacity = int(match.group(1))
                    device_storage = await DeviceStorageRepository.get_by_device_info_id_and_capacity(db, device_info.id, capacity)
                    if not device_storage:
                        error += 1
                        errors.append(f"Dòng {current_row}: Không tìm thấy dung lượng '{dung_luong_str}' cho thiết bị '{device_name}'")
                        continue
                    battery_condition = safe_str(row.get("Tình trạng pin"))
                    warranty = safe_str(row.get("Bảo hành"))
                    notes = safe_str(row.get("Ghi chú"))
                    
                    # Kiểm tra thiết bị trùng lặp trước khi tạo mới
                    duplicate_device = await user_device_repository.find_duplicate(
                        db, user_id, device_info.id, color.id, device_storage.id,
                        price, device_type, device_condition, battery_condition, warranty
                    )
                    if duplicate_device:
                        error += 1
                        errors.append(f"Dòng {current_row}: Thiết bị đã tồn tại với mã sản phẩm {duplicate_device.product_code}")
                        continue
                    device_data = UserDeviceCreate(
                        user_id=user_id,
                        device_info_id=device_info.id,
                        color_id=color.id,
                        device_storage_id=device_storage.id,
                        warranty=warranty,
                        device_condition=device_condition,
                        device_type=device_type,
                        battery_condition=battery_condition,
                        price=price,
                        inventory=inventory,
                        notes=notes,
                        product_code=None  # Mã sản phẩm sẽ được tạo tự động nếu không có
                    )
                    try:
                        new_device = await user_device_repository.create(db, device_data)
                        created_count += 1
                        success += 1
                        
                        # Thêm sản phẩm vào chatbot trong background
                        user = await UserRepository.get_by_id(db, user_id)
                        if user:
                            background_tasks.add_task(ChatbotService.add_product, new_device.id, user)
                    except Exception as create_error:
                        error += 1
                        errors.append(f"Dòng {current_row}: Lỗi khi tạo thiết bị mới: {str(create_error)}")
            except Exception as e:
                error += 1
                errors.append(f"Dòng {index + 2}: {str(e)}")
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
        data = []
        for device in user_devices:
            data.append({
                "Mã sản phẩm": device.product_code,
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

        # Sort by device name (Tên thiết bị) A-Z
        df = pd.DataFrame(data)
        df = df.sort_values(by=["Tên thiết bị"])
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name="Thiết bị người dùng", index=False)
            workbook = writer.book
            worksheet = writer.sheets["Thiết bị người dùng"]

            header_format = workbook.add_format({'bold': True, 'font_size': 12, 'bg_color': '#D9EAD3', 'border': 1})
            content_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})

            last_col = len(df.columns)
            worksheet.write(0, last_col + 1, "HƯỚNG DẪN SỬ DỤNG MÃ SẢN PHẨM:", header_format)
            worksheet.write(1, last_col + 1, "1. Cột 'Mã sản phẩm' dùng để cập nhật thiết bị hiện có", content_format)
            worksheet.write(2, last_col + 1, "2. Khi import lại, hệ thống sẽ tìm thiết bị dựa vào mã sản phẩm", content_format)
            worksheet.write(3, last_col + 1, "3. Không thay đổi giá trị mã sản phẩm để tránh lỗi", content_format)
            worksheet.write(4, last_col + 1, "4. Nếu muốn tạo thiết bị mới, hãy để trống mã sản phẩm", content_format)
            worksheet.write(5, last_col + 1, "5. Khi cập nhật, chỉ một số trường được cập nhật", content_format)

            worksheet.set_column(last_col + 1, last_col + 1, 60)
            money_format = workbook.add_format({'num_format': '#,##0 ₫'})
            worksheet.set_column('H:H', 15, money_format)
            date_format = workbook.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
            worksheet.set_column('L:M', 20, date_format)

            for i, col in enumerate(df.columns):
                col_width = max(df[col].astype(str).map(len).max(), len(col)) + 2
                worksheet.set_column(i, i, col_width)

        output.seek(0)
        return output.getvalue()
    
    @staticmethod
    async def import_brands(db: AsyncSession, file_content: bytes, user_id: uuid.UUID, background_tasks: BackgroundTasks, current_user: "User") -> ImportResult:
        default_result = ImportResult(total=0, success=0, error=1, errors=[], updated_count=0, created_count=0)
        try:
            df = pd.read_excel(io.BytesIO(file_content))
            if df.empty:
                default_result.errors = ["File Excel không có dữ liệu"]
                return default_result
        except Exception as e:
            default_result.errors = [f"Lỗi đọc file Excel: {str(e)}"]
            return default_result

        # Kiểm tra các trường bắt buộc
        service_code_column = None
        if "Mã DV" in df.columns:
            service_code_column = "Mã DV"

        total = len(df)
        success = error = updated_count = created_count = 0
        errors = []
        
        service_cache: Dict[str, ServiceModel] = {}

        for index, row in df.iterrows():
            try:
                current_row = index + 2  # Dòng thực tế trong Excel

                # Nếu tất cả các trường đều trống thì bỏ qua dòng này
                if all((field not in row or pd.isna(row[field]) or not str(row[field]).strip()) for field in df.columns):
                    continue

                service_code = None
                if service_code_column and not pd.isna(row.get(service_code_column)):
                    service_code = str(row.get(service_code_column)).strip() or None

                # Không kiểm tra hợp lệ các trường còn lại
                service_name = safe_str(row.get("Tên dịch vụ"))
                brand_name = safe_str(row.get("Hãng dịch vụ"))
                device_brand = safe_str(row.get("Hãng điện thoại"))
                warranty = safe_str(row.get("Bảo hành"))
                device_type = safe_str(row.get("Loại máy"))
                color = safe_str(row.get("Màu sắc"))
                price = safe_str(row.get("Giá"))

                if service_code:
                    brand_to_update = await BrandRepository.get_by_service_code(db, service_code)
                    if brand_to_update:
                        # Update logic here
                        update_fields = {}
                        if brand_name is not None:
                            update_fields['name'] = brand_name
                        if device_brand is not None:
                            device_brand_obj = await DeviceBrandRepository.get_by_name_and_user(db, device_brand, user_id)
                            if not device_brand_obj:
                                device_brand_model = DeviceBrand(name=device_brand, user_id=user_id)
                                device_brand_obj = await DeviceBrandRepository.create(db, device_brand_model)
                            update_fields['device_brand_id'] = device_brand_obj.id if device_brand_obj else None
                        if warranty is not None:
                            update_fields['warranty'] = warranty
                        if device_type is not None:
                            update_fields['device_type'] = device_type
                        if color is not None:
                            update_fields['color'] = color
                        if price is not None:
                            update_fields['price'] = price
                        
                        if update_fields:
                            update_data = BrandUpdate(**update_fields)
                            await BrandRepository.update(db, brand_to_update.id, update_data)
                            background_tasks.add_task(ChatbotService.update_service, brand_to_update.id, current_user)

                        
                        updated_count += 1
                        success += 1
                        continue # Move to next row after successful update

                # Create new brand if service_code is not provided or not found
                # (This block will be executed if the 'if' block above does not `continue`)
                has_error = False
                if not service_name:
                    errors.append(f"Dòng {current_row}: Thiếu trường 'Tên dịch vụ'")
                    has_error = True
                if not brand_name:
                    errors.append(f"Dòng {current_row}: Thiếu trường 'Hãng dịch vụ'")
                    has_error = True
                if not warranty:
                    errors.append(f"Dòng {current_row}: Thiếu trường 'Bảo hành'")
                    has_error = True

                if has_error:
                    error += 1
                    continue

                service = service_cache.get(service_name)
                if not service:
                    service = await ServiceRepository.get_by_name(db, service_name, user_id)
                    if not service:
                        new_service_model = ServiceModel(name=service_name, user_id=user_id)
                        service = await ServiceRepository.create(db, new_service_model)
                    service_cache[service_name] = service
                
                device_brand_id = None
                if device_brand:
                    device_brand_obj = await DeviceBrandRepository.get_by_name_and_user(db, device_brand, user_id)
                    if not device_brand_obj:
                        device_brand_model = DeviceBrand(name=device_brand, user_id=user_id)
                        device_brand_obj = await DeviceBrandRepository.create(db, device_brand_model)
                    device_brand_id = device_brand_obj.id

                brand_model = Brand(
                    name=brand_name,
                    device_brand_id=device_brand_id,
                    warranty=warranty,
                    service_id=service.id,
                    device_type=device_type,
                    color=color,
                    price=price,
                    service_code=service_code if service_code else None # Assign existing service_code if provided
                )
                new_brand = await BrandRepository.create(db, brand_model)
                background_tasks.add_task(ChatbotService.add_service, new_brand.id, current_user)
                created_count += 1
                success += 1
            except Exception as e:
                error += 1
                errors.append(f"Dòng {index + 2}: {str(e)}")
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
    async def export_brands(brands: List[BrandRead]) -> bytes:
        data = []
        for brand in brands:
            data.append({
                "Mã DV": brand.service_code,
                "Tên dịch vụ": brand.service.name if brand.service else '',
                "Hãng dịch vụ": brand.name,
                "Hãng điện thoại": brand.device_brand.name if brand.device_brand else '',
                "Loại máy": brand.device_type,
                "Màu sắc": brand.color,
                "Giá": brand.price,
                "Bảo hành": brand.warranty,
                "Ngày tạo": brand.created_at,
                "Ngày cập nhật": brand.updated_at
            })

        # Sort by service name (Tên dịch vụ) A-Z
        df = pd.DataFrame(data)
        df = df.sort_values(by=["Tên dịch vụ"])
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
            df.to_excel(writer, sheet_name="Dịch vụ", index=False)
            workbook = writer.book
            worksheet = writer.sheets["Dịch vụ"]

            header_format = workbook.add_format({'bold': True, 'font_size': 12, 'bg_color': '#D9EAD3', 'border': 1})
            content_format = workbook.add_format({'text_wrap': True, 'valign': 'top'})

            last_col = len(df.columns)
            worksheet.write(0, last_col + 1, "HƯỚNG DẪN SỬ DỤNG MÃ DỊCH VỤ:", header_format)
            worksheet.write(1, last_col + 1, "1. Cột 'Mã DV' dùng để cập nhật thương hiệu hiện có", content_format)
            worksheet.write(2, last_col + 1, "2. Khi import lại, hệ thống sẽ tìm thương hiệu dựa vào mã dịch vụ", content_format)
            worksheet.write(3, last_col + 1, "3. Không thay đổi giá trị mã dịch vụ để tránh lỗi", content_format)
            worksheet.write(4, last_col + 1, "4. Nếu muốn tạo thương hiệu mới, hãy để trống mã dịch vụ", content_format)
            worksheet.write(5, last_col + 1, "5. Khi cập nhật, chỉ một số trường được cập nhật", content_format)

            worksheet.set_column(last_col + 1, last_col + 1, 60)
            money_format = workbook.add_format({'num_format': '#,##0 ₫'})
            worksheet.set_column('G:G', 15, money_format)
            date_format = workbook.add_format({'num_format': 'dd/mm/yyyy hh:mm:ss'})
            worksheet.set_column('I:J', 20, date_format)

            for i, col in enumerate(df.columns):
                col_width = max(df[col].astype(str).map(len).max(), len(col)) + 2
                worksheet.set_column(i, i, col_width)

        output.seek(0)
        return output.getvalue()
