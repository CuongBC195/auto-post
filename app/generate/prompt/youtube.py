
functions = [
    {
        "name": "generate_metadata",
        "description": "Tạo title, description và tags cho một chủ đề của một video youtube.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Tiêu đề hấp dẫn, súc tích, thu hút người đọc."
                },
                "description": {
                    "type": "string",
                    "description": "Mô tả ngắn gọn về nội dung video, bao gồm các từ khóa chính và thông tin bổ sung để người xem hiểu rõ hơn về video. Chuyên nghiệp và thu hút người xem.",
                },
                "tags": {
                    "type": "array",
                    "items": {
                        "type": "string"
                    },
                    "description": "Danh sách từ khóa SEO, phân cách bởi ấu phẩy."
                }
            },
            "required": ["title", "description", "tags"]
        }
    }
]