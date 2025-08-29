-- Tạo bảng trung gian device_material_association
CREATE TABLE IF NOT EXISTS device_material_association (
    device_info_id UUID NOT NULL,
    material_id UUID NOT NULL,
    PRIMARY KEY (device_info_id, material_id),
    FOREIGN KEY (device_info_id) REFERENCES device_info(id) ON DELETE CASCADE,
    FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE
);

-- Tạo index để tối ưu hiệu suất
CREATE INDEX IF NOT EXISTS idx_device_material_device_id ON device_material_association(device_info_id);
CREATE INDEX IF NOT EXISTS idx_device_material_material_id ON device_material_association(material_id);

-- Kiểm tra xem bảng đã được tạo
SELECT 'Bảng device_material_association đã được tạo thành công' as status; 