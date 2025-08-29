-- Kiểm tra xem bảng device_material_association có tồn tại không
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'device_material_association') THEN
        -- Tạo bảng nếu chưa tồn tại
        CREATE TABLE device_material_association (
            device_info_id UUID NOT NULL,
            material_id UUID NOT NULL,
            PRIMARY KEY (device_info_id, material_id),
            FOREIGN KEY (device_info_id) REFERENCES device_info(id) ON DELETE CASCADE,
            FOREIGN KEY (material_id) REFERENCES materials(id) ON DELETE CASCADE
        );
        
        -- Tạo index
        CREATE INDEX idx_device_material_device_id ON device_material_association(device_info_id);
        CREATE INDEX idx_device_material_material_id ON device_material_association(material_id);
        
        RAISE NOTICE 'Bảng device_material_association đã được tạo thành công';
    ELSE
        RAISE NOTICE 'Bảng device_material_association đã tồn tại';
    END IF;
END $$;

-- Hiển thị danh sách tất cả các bảng
\dt

-- Hiển thị cấu trúc bảng device_material_association nếu tồn tại
\dt device_material_association

-- Kiểm tra foreign key constraints
SELECT 
    tc.table_name, 
    kcu.column_name, 
    ccu.table_name AS foreign_table_name,
    ccu.column_name AS foreign_column_name 
FROM 
    information_schema.table_constraints AS tc 
    JOIN information_schema.key_column_usage AS kcu
      ON tc.constraint_name = kcu.constraint_name
      AND tc.table_schema = kcu.table_schema
    JOIN information_schema.constraint_column_usage AS ccu
      ON ccu.constraint_name = tc.constraint_name
      AND ccu.table_schema = tc.table_schema
WHERE tc.constraint_type = 'FOREIGN KEY' 
    AND tc.table_name = 'device_material_association'; 