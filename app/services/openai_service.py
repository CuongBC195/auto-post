import json
from typing import Optional, Dict, Union, List

from openai import AsyncOpenAI
from app.configs.settings import settings
import logging

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
except ImportError:
    genai = None
    GenerationConfig = None

model_openai = "gpt-4o"
model_gemini = "gemini-2.5-flash-preview-04-17"

logger = logging.getLogger(__name__)

class AIService:
    @staticmethod
    async def generate_content(
        prompt: str,
        ai_platform: str,
        temperature: float = 0.8,
        max_tokens: Optional[int] = 1024,
        platform: Optional[str] = None,
        brand_name: Optional[str] = None,
        posting_purpose: Optional[str] = None,
        call_to_action: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        custom_system_prompt: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> Union[str, Dict]:
        try:
            if not api_key:
                raise ValueError("Thiếu API key.")

            # ==== System Prompt Setup ====
            default_prompt = (
                "Bạn là chuyên gia viết nội dung cho video marketing và mạng xã hội. "
                "Hãy viết bài đăng ngắn gọn, hấp dẫn, dễ lan truyền và phù hợp với từng nền tảng. "
                "Có thể dùng emoji nếu phù hợp và trình bày bằng markdown. "
                "Chỉ cung cấp nội dung bài đăng, không giải thích hoặc trả lời."
            )
            
            system_prompt = (
                f"{custom_system_prompt.strip()}\n{default_prompt}"
                if custom_system_prompt else default_prompt
            )
            # ==== Platform-specific Prompt Customization ====
            platform = platform or ""
            platform = platform.lower()

            if platform in ["facebook-reels", "instagram-reels"]:
                system_prompt += (
                    "\nTạo nội dung hấp dẫn cho video ngắn dạng Reels. Mở đầu thật ấn tượng để thu hút người xem ngay trong vài giây đầu tiên. "
                    "Sử dụng emoji phù hợp để tăng tính biểu cảm và thu hút sự chú ý."
                )
                if brand_name:
                    system_prompt += f"\n[Brand]: {brand_name.strip()}"
                if posting_purpose:
                    system_prompt += f"\n[Mục đích bài đăng]: {posting_purpose.strip()}"
                if call_to_action:
                    system_prompt += f"\nKết thúc bài bằng lời kêu gọi hành động: {call_to_action.strip()}"
                if hashtags:
                    system_prompt += f"\nHashtags nên có: {' '.join(hashtags)}"

            elif platform in ["youtube"]:
                system_prompt += (
                    "\nTạo tiêu đề hấp dẫn (≤100 ký tự), mô tả chi tiết, và danh sách thẻ tags được sinh ra từ nội dung bài đăng cho video YouTube. "
                    "Kết quả trả về theo định dạng JSON (chỉ trả ra kết quả JSON theo cấu trúc dưới):"
                    "\n{ \"title\": string, \"description\": string, \"tags\": string[] }"
                )

            elif platform in ["facebook-page", "instagram-feed"]:
                system_prompt += (
                    "\nTạo caption hấp dẫn, thu hút phù hợp đăng bài viết thông thường, đăng ảnh. "
                    "Có thể thêm emoji nếu phù hợp với thương hiệu."
                )

                if brand_name:
                    system_prompt += f"\n[Brand]: {brand_name.strip()}"
                if posting_purpose:
                    system_prompt += f"\n[Mục đích bài đăng]: {posting_purpose.strip()}"
                if call_to_action:
                    system_prompt += f"\nKết thúc bài bằng lời kêu gọi hành động: {call_to_action.strip()}"
                if hashtags:
                    system_prompt += f"\nHashtags nên có: {' '.join(hashtags)}"

            full_prompt = f"{system_prompt}\n\n{prompt}"

            # ==== AI Platform Handling ====
            if ai_platform == "openai":
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=api_key)
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
                response = await client.chat.completions.create(
                    model=model_openai,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                content = response.choices[0].message.content.strip()

                if platform == "youtube":
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError:
                        return {
                            "title": "",
                            "description": content.description,
                            "tags": content.tags
                        }
                return content

            elif ai_platform == "gemini":
                import google.generativeai as genai
                from google.generativeai.types import GenerationConfig

                genai.configure(api_key=api_key)
                config = {
                    "temperature": temperature,
                    "max_output_tokens": max_tokens or 2048,
                }

                if platform == "youtube":
                    full_prompt += (
                        "\nTrả kết quả dưới dạng JSON với các trường: title, description, tags (array)."
                    )
                    config["response_mime_type"] = "application/json"

                gemini_config = GenerationConfig(**config)
                model_instance = genai.GenerativeModel(
                    model_name=model_gemini,
                    generation_config=gemini_config
                )

                chat = model_instance.start_chat(history=[])
                response = chat.send_message(full_prompt)
                content = response.text.strip()

                if platform == "youtube":
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError:
                        return {
                            "title": "Untitled",
                            "description": content,
                            "tags": []
                        }
                return content

            else:
                raise ValueError(f"`ai_platform` không hợp lệ: {ai_platform}")

        except Exception as e:
            logger.exception("Lỗi khi sinh nội dung AI")
            raise RuntimeError(f"Lỗi sinh nội dung AI: {str(e)}") from e
