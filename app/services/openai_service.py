import json
from typing import Optional, Dict, Union, List

from openai import AsyncOpenAI
from app.configs.settings import settings
import logging
import re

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
            )
            
            system_prompt = (
                custom_system_prompt.strip() if custom_system_prompt else default_prompt
            )
            # ==== Platform-specific Prompt Customization ====
            platform = platform or ""
            platform = platform.lower()

            if platform in ["facebook-reels", "instagram-reels"]:
                system_prompt += (
                    "\nViết một đoạn mô tả ngắn, trung lập cho video ngắn dạng Reels trên mạng xã hội. "
                    "Nội dung nên tập trung chia sẻ thông tin hữu ích, phù hợp với cộng đồng, có thể sử dụng emoji nếu phù hợp để tăng tính biểu cảm. "
                )
                if brand_name:
                    system_prompt += f"\n[Thương hiệu]: {brand_name.strip()}"
                if posting_purpose:
                    system_prompt += f"\n[Mục đích bài đăng]: {posting_purpose.strip()}"
                if call_to_action:
                    system_prompt += f"\nCó thể kết thúc bằng một lời nhắc nhẹ nhàng, không mang tính thương mại: {call_to_action.strip()}"
                if hashtags:
                    system_prompt += f"\nHashtags liên quan: {' '.join(hashtags)}"

            elif platform in ["youtube"]:
                # Prompt cho Gemini: trung tính, tránh từ khóa quảng cáo, ép buộc
                system_prompt += (
                    "\nHãy viết một đoạn mô tả trung lập cho video YouTube. "
                    "Đoạn mô tả gồm: tiêu đề (≤100 ký tự), mô tả chi tiết, và danh sách thẻ tags liên quan. "
                    "Trả về kết quả ở định dạng JSON như sau (KHÔNG bọc trong bất kỳ key nào khác):\n"
                    '{\n  "title": "Thông tin về thiết bị điện tử năm 2023",\n  "description": "Bài viết trình bày các đặc điểm, chức năng và ứng dụng của thiết bị điện tử này trong đời sống hiện đại.",\n  "tags": ["thiết bị điện tử", "thông tin", "năm 2023"]\n}'
                    "\nMỗi trường phải có giá trị phù hợp, không để trống. Chỉ trả về JSON, không thêm giải thích nào khác."
                )

            elif platform in ["facebook-page", "instagram-feed"]:
                system_prompt += (
                    "\nViết một caption trung lập, chia sẻ thông tin hữu ích hoặc cảm hứng phù hợp đăng bài viết thông thường hoặc đăng ảnh trên mạng xã hội. "
                    "Có thể sử dụng emoji nếu phù hợp với nội dung và thương hiệu. "
                )
                if brand_name:
                    system_prompt += f"\n[Thương hiệu]: {brand_name.strip()}"
                if posting_purpose:
                    system_prompt += f"\n[Mục đích bài đăng]: {posting_purpose.strip()}"
                if call_to_action:
                    system_prompt += f"\nCó thể kết thúc bằng một lời nhắc nhẹ nhàng, không mang tính thương mại: {call_to_action.strip()}"
                if hashtags:
                    system_prompt += f"\nHashtags liên quan: {' '.join(hashtags)}"

            full_prompt = f"{system_prompt}\n\n{prompt}"

            # ==== AI Platform Handling ====
            if ai_platform == "openai":
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=api_key)
                # Function schema cho YouTube
                youtube_function = {
                    "name": "create_youtube_post",
                    "description": "Sinh nội dung YouTube với title, description, tags",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "title": {
                                "type": "string",
                                "description": "Tiêu đề video YouTube (≤100 ký tự)"
                            },
                            "description": {
                                "type": "string",
                                "description": "Mô tả chi tiết cho video YouTube"
                            },
                            "tags": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Danh sách thẻ tags cho video YouTube"
                            }
                        },
                        "required": ["title", "description", "tags"]
                    }
                }
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ]
                if platform == "youtube":
                    response = await client.chat.completions.create(
                        model=model_openai,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        functions=[youtube_function],
                        function_call={"name": "create_youtube_post"}
                    )
                    # Lấy kết quả từ function_call
                    func_args = response.choices[0].message.function_call.arguments
                    try:
                        return json.loads(func_args)
                    except Exception:
                        return {
                            "title": "",
                            "description": func_args,
                            "tags": []
                        }
                else:
                    response = await client.chat.completions.create(
                        model=model_openai,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens
                    )
                    content = response.choices[0].message.content.strip()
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
                        "\nViết một đoạn mô tả trung lập cho video YouTube về một thiết bị điện tử. "
                        "Đoạn mô tả gồm: tiêu đề (≤100 ký tự), mô tả chi tiết, và danh sách thẻ tags liên quan. "
                        "Trả về kết quả ở định dạng JSON như sau (KHÔNG bọc trong bất kỳ key nào khác):\n"
                        '{\n  "title": "Thông tin về thiết bị điện tử năm 2023",\n  "description": "Bài viết trình bày các đặc điểm, chức năng và ứng dụng của thiết bị điện tử này trong đời sống hiện đại.",\n  "tags": ["thiết bị điện tử", "thông tin", "năm 2023"]\n}'
                        "\nMỗi trường phải có giá trị phù hợp, không để trống. Chỉ trả về JSON, không thêm giải thích nào khác."
                    )
                    config["response_mime_type"] = "application/json"

                gemini_config = GenerationConfig(**config)
                model_instance = genai.GenerativeModel(
                    model_name=model_gemini,
                    generation_config=gemini_config
                )

                chat = model_instance.start_chat(history=[])
                response = chat.send_message(full_prompt)
                # Xử lý lỗi an toàn Gemini
                candidate = getattr(response, 'candidates', [None])[0]
                finish_reason = getattr(candidate, 'finish_reason', None) if candidate else None
                try:
                    content = response.text.strip()
                except Exception:
                    return {
                        "error": "Nội dung bị chặn bởi bộ lọc an toàn của Gemini hoặc không thể sinh nội dung phù hợp. Vui lòng thử lại với prompt khác hoặc kiểm tra nội dung."
                    }
                if finish_reason != "STOP":
                    return {
                        "error": "Nội dung bị chặn bởi bộ lọc an toàn của Gemini hoặc không thể sinh nội dung phù hợp. Vui lòng thử lại với prompt khác hoặc kiểm tra nội dung."
                    }

                if platform == "youtube":
                    try:
                        data = json.loads(content)
                        result = AIService.extract_youtube_json(data)
                        if result:
                            return result
                    except json.JSONDecodeError:
                        match = re.search(r'\{[\s\S]*\}', content)
                        if match:
                            try:
                                data = json.loads(match.group(0))
                                result = AIService.extract_youtube_json(data)
                                if result:
                                    return result
                            except Exception:
                                pass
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

    @staticmethod
    def extract_youtube_json(obj):
        if isinstance(obj, dict) and set(obj.keys()) >= {"title", "description", "tags"}:
            return {
                "title": obj["title"],
                "description": obj["description"],
                "tags": obj["tags"]
            }
        if isinstance(obj, dict):
            for v in obj.values():
                res = AIService.extract_youtube_json(v)
                if res:
                    return res
        return None
