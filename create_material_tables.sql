-- Tạo bảng materials
CREATE TABLE IF NOT EXISTS materials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR NOT NULL,
    description VARCHAR,
    user_id UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW()
);

-- Tạo index cho bảng materials
CREATE INDEX IF NOT EXISTS idx_materials_name ON materials(name);
CREATE INDEX IF NOT EXISTS idx_materials_user_id ON materials(user_id);

-- Tạo bảng trung gian device_material_association
CREATE TABLE IF NOT EXISTS device_material_association (
    device_info_id UUID NOT NULL,
    material_id UUID NOT NULL,
    PRIMARY KEY (device_info_id, material_id),
    FOREIGN KEY (device_info_id) REFERENCES device_info(id) ON DELETE CASCADE,
    FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE
);

-- Tạo index cho bảng association
CREATE INDEX IF NOT EXISTS idx_device_material_device_id ON device_material_association(device_info_id);
CREATE INDEX IF NOT EXISTS idx_device_material_material_id ON device_material_association(material_id);

-- Thêm comment cho các bảng
COMMENT ON TABLE materials IS 'Bảng lưu trữ thông tin về các vật liệu (Nhôm, Thép không gỉ, Nhựa, Kính, v.v.)';
COMMENT ON TABLE device_material_association IS 'Bảng trung gian cho quan hệ nhiều-nhiều giữa DeviceInfo và Material';

-- Thêm comment cho các cột
COMMENT ON COLUMN materials.id IS 'ID duy nhất của vật liệu';
COMMENT ON COLUMN materials.name IS 'Tên vật liệu (ví dụ: Nhôm, Thép không gỉ, Nhựa, Kính)';
COMMENT ON COLUMN materials.description IS 'Mô tả chi tiết về vật liệu';
COMMENT ON COLUMN materials.user_id IS 'ID của người dùng tạo vật liệu (null cho vật liệu mặc định)';
COMMENT ON COLUMN materials.created_at IS 'Thời gian tạo';
COMMENT ON COLUMN materials.updated_at IS 'Thời gian cập nhật cuối cùng';

COMMENT ON COLUMN device_material_association.device_info_id IS 'ID của thiết bị';
COMMENT ON COLUMN device_material_association.material_id IS 'ID của vật liệu'; 