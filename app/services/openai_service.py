import json
from typing import Optional, Dict, Union

from openai import AsyncOpenAI
from app.configs.settings import settings
import logging

try:
    import google.generativeai as genai
    from google.generativeai.types import GenerationConfig
except ImportError:
    genai = None
    GenerationConfig = None

MODEL_TYPE = str
logger = logging.getLogger(__name__)

class AIService:
    @staticmethod
    async def generate_content(
        prompt: str,
        model: MODEL_TYPE = "gpt-4o",
        temperature: float = 0.8,
        max_tokens: Optional[int] = None,
        platform: Optional[str] = None,
        brand_name: Optional[str] = None,
        posting_purpose: Optional[str] = None,
        platform_specific_data: Optional[Dict] = None,
        custom_system_prompt: Optional[str] = None,
        ai_platform: str = "gemini",
        api_key: Optional[str] = None,
    ) -> Union[str, Dict]:
        try:
            default_prompt = (
                "Bạn là một chuyên gia sáng tạo nội dung cho video marketing và mạng xã hội. "
                "Bạn luôn viết nội dung ngắn gọn, súc tích, thu hút, dễ lan truyền (viral) và phù hợp từng nền tảng. chỉ trả ra nội dung cần thiết cho bài đăng không thừa nội dung như tuyệt vời hay bạn đúng,..."
            )
            system_prompt = custom_system_prompt.strip() if custom_system_prompt else default_prompt

            is_youtube = (
                (platform and platform.lower() == "youtube") or
                (platform_specific_data and platform_specific_data.get("type", "").lower() == "youtube")
            )

            post_format = ""
            call_to_action = ""
            hashtags = []

            if platform_specific_data and isinstance(platform_specific_data, dict):
                post_format = platform_specific_data.get("type", "").lower()
                call_to_action = platform_specific_data.get("call_to_action", "")
                hashtags = platform_specific_data.get("hashtags", [])
                posting_purpose = platform_specific_data.get("posting_purpose", posting_purpose)

                if post_format == "short_video":
                    system_prompt += (
                        "\nHãy tạo nội dung phù hợp cho video ngắn (short video) cho nền tảng. "
                        "Mô tả cần thu hút, gọn gàng, gây ấn tượng trong vài giây đầu tiên. "
                        "Chỉ cần mô tả 1-2 dòng ngắn gọn."
                    )
                elif post_format == "long_video":
                    system_prompt += (
                        "\nHãy viết nội dung cho video dài (long video). "
                        "Tiêu đề phải hấp dẫn, mô tả chi tiết để giữ chân người xem, kèm theo danh sách hashtag phù hợp."
                    )
                elif post_format == "youtube":
                    system_prompt += (
                        "\nHãy tạo tiêu đề hấp dẫn (title), phần mô tả chi tiết (description), và danh sách thẻ tag cho video YouTube tiêu đề không được nhập quá 100 ký tự. "
                        "Trả kết quả về định dạng JSON:"
                        "\n{ \"title\": string, \"description\": string, \"tags\": string[] }"
                    )

            if call_to_action:
                system_prompt += f"\nKết thúc nội dung bằng lời kêu gọi hành động như: \"{call_to_action}\"."
            if hashtags:
                hashtag_str = " ".join(hashtags)
                system_prompt += f"\nCác hashtag nên bao gồm: {hashtag_str}."

            if brand_name:
                system_prompt += f"\n[Brand]: {brand_name}"
            if posting_purpose:
                system_prompt += f"\n[Posting Purpose]: {posting_purpose}"

            if ai_platform == "openai":
                if not api_key:
                    raise ValueError("Thiếu OpenAI API key.")
                client = AsyncOpenAI(api_key=api_key)
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ]

                if is_youtube:
                    if 'functions' not in globals():
                        raise ImportError("`functions` module for OpenAI not found.")

                    response = await client.chat.completions.create(
                        model=model,
                        messages=messages,
                        functions=functions.get_youtube_functions(),
                        function_call={"name": "generate_metadata"},
                        temperature=temperature,
                        max_tokens=max_tokens,
                        timeout=30,
                    )
                    function_call = response.choices[0].message.function_call
                    if function_call and function_call.arguments:
                        try:
                            return json.loads(function_call.arguments)
                        except json.JSONDecodeError:
                            return {
                                "title": "Untitled",
                                "description": function_call.arguments,
                                "tags": [],
                                "privacy_status": "public",
                                "content_type": "regular",
                                "shorts_hashtags": [],
                            }
                    else:
                        return {
                            "title": "Untitled",
                            "description": response.choices[0].message.content,
                            "tags": [],
                            "privacy_status": "public",
                            "content_type": "regular",
                            "shorts_hashtags": [],
                        }
                else:
                    response = await client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        timeout=30,
                    )
                    return response.choices[0].message.content.strip()

            elif ai_platform == "gemini":
                if not genai:
                    raise ImportError("Chưa cài đặt `google-generativeai`.")
                if not api_key:
                    raise ValueError("Thiếu Gemini API key.")

                genai.configure(api_key=api_key)

                gemini_generation_config_dict = {
                    "temperature": temperature,
                    "max_output_tokens": max_tokens if max_tokens is not None else 2048,
                }

                if is_youtube:
                    system_prompt += (
                        "\nVui lòng trả về kết quả ở định dạng JSON với các trường: title (string), description (string), tags (array of strings)."
                        "\nĐảm bảo định dạng JSON hợp lệ tuyệt đối."
                    )
                    gemini_generation_config_dict["response_mime_type"] = "application/json"
                    gemini_generation_config_dict["response_schema"] = {
                        "type": "OBJECT",
                        "properties": {
                            "title": {"type": "STRING"},
                            "description": {"type": "STRING"},
                            "tags": {"type": "ARRAY", "items": {"type": "STRING"}}
                        },
                        "required": ["title", "description", "tags"]
                    }

                gemini_generation_config = GenerationConfig(**gemini_generation_config_dict)
                model_instance = genai.GenerativeModel(
                    model_name="gemini-2.5-flash",
                    generation_config=gemini_generation_config,
                )

                full_prompt = f"{system_prompt}\n\n{prompt}"
                chat = model_instance.start_chat(history=[])
                response = chat.send_message(full_prompt)
                content = response.text.strip()

                if is_youtube:
                    try:
                        return json.loads(content)
                    except json.JSONDecodeError:
                        return {
                            "title": "Untitled",
                            "description": content,
                            "tags": [],
                        }
                else:
                    return content

            else:
                raise ValueError(f"`ai_platform` không hợp lệ: {ai_platform}")

        except Exception as e:
            logger.exception(f"Lỗi khi sinh nội dung AI: {e}")
            raise RuntimeError(f"Lỗi sinh nội dung AI: {e}") from e
