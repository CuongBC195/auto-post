import streamlit as st
import json
from typing import Optional
from app.generate.llm.gpt import generate_metadata

def generate_video_metadata(content: str) -> Optional[dict]:
    """Generate video metadata using OpenAI GPT"""
    try:
        completion = generate_metadata(content)
        if completion and completion.choices:
            metadata = json.loads(completion.choices[0].message.function_call.arguments)
            youtube_data = {
                "title": metadata["title"],
                "description": metadata["description"],
                "tags": ", ".join(metadata["tags"])
            }
            return youtube_data
        else:
            st.error("Không thể tạo metadata cho video")
            return None
    except Exception as e:
        st.error(f"Lỗi khi tạo metadata: {str(e)}")
        return None