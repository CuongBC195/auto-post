-- Tạo bảng materials (đơn giản)
CREATE TABLE materials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR NOT NULL,
    description VARCHAR,
    user_id UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Tạo bảng trung gian device_material_association
CREATE TABLE device_material_association (
    device_info_id UUID NOT NULL,
    material_id UUID NOT NULL,
    PRIMARY KEY (device_info_id, material_id),
    FOREIGN KEY (device_info_id) REFERENCES device_info(id),
    FOREIGN KEY (material_id) REFERENCES materials(id)
); 