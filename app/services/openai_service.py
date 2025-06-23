import os
from typing import Optional, Dict
import json

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletion

from app.configs.settings import settings
from app.generate.prompt.youtube import functions

client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

MODEL_TYPE = str


class OpenAIService:
    """Wrapper đơn giản gọi OpenAI Chat Completion"""

    @staticmethod
    async def generate_content(
        prompt: str,
        model: MODEL_TYPE = "gpt-4o",
        temperature: float = 0.8,
        max_tokens: Optional[int] = None,
        platform: Optional[str] = None,  # giữ lại nếu dùng cho mục đích khác
        brand_name: Optional[str] = None,
        posting_purpose: Optional[str] = None,
        platform_specific_data: Optional[Dict] = None,
        custom_system_prompt: Optional[str] = None,
    ) -> str:
        """
        Generate content using OpenAI API

        Args:
            prompt: Base prompt from user
            model: OpenAI model to use
            temperature: Controls randomness (0-1)
            max_tokens: Maximum tokens in response
            platform: Optional, can be used separately
            brand_name: Optional, brand name for context
            platform_specific_data: Optional dict, contains post_format (e.g., 'reel', 'youtube')
            custom_system_prompt: Optional, user's custom system prompt
        """
        try:
            # System prompt gốc
            default_prompt = (
                "Bạn là một chuyên gia sáng tạo nội dung cho video marketing và mạng xã hội. "
                "Bạn luôn viết nội dung ngắn gọn, súc tích, thu hút, dễ lan truyền (viral) và phù hợp từng nền tảng. "
                "Bạn sử dụng markdown để trình bày nội dung cho dễ đọc."
            )
            if custom_system_prompt and custom_system_prompt.strip():
                system_prompt = custom_system_prompt.strip()
            else:
                system_prompt = default_prompt

            # Nối các rule platform/call_to_action/hashtag nếu có
            posting_purpose = None
            if platform_specific_data and isinstance(platform_specific_data, dict):
                post_format = platform_specific_data.get("type", "").lower()
                call_to_action = platform_specific_data.get("call_to_action", "")
                hashtags = platform_specific_data.get("hashtags", [])
                posting_purpose = platform_specific_data.get("posting_purpose", None)

                if post_format in ["reel", "facebook", "shorts"]:
                    system_prompt += (
                        "\nKhi post_format là reel, hãy tạo video script phù hợp với nội dung, gồm mô tả visual, overlay text và voiceover. "
                        "Nội dung cần ngắn gọn, thu hút và phù hợp video ngắn, chỉ cần 1-2 dòng thôi."
                    )
                elif post_format == "youtube":
                    system_prompt += (
                        "\nKhi post_format là youtube, hãy tạo tiêu đề hấp dẫn (title), phần mô tả nội dung chi tiết (description) và danh sách thẻ tag liên quan, phù hợp với nội dung đăng của youtube."
                    )
                elif post_format == "facebook":
                    system_prompt += (
                        "\nKhi post_format là facebook, hãy viết caption lôi cuốn, thêm emoji nếu phù hợp, đoạn mô tả súc tích, và hashtag đi kèm, phù hợp với nội dung đăng của facebook page để bán sản phẩm."
                    )
                if call_to_action:
                    system_prompt += f"\nKết thúc nội dung bằng lời kêu gọi hành động như: \"{call_to_action}\"."
                if hashtags:
                    hashtag_str = " ".join(hashtags)
                    system_prompt += f"\nCác hashtag nên bao gồm: {hashtag_str}."

            # Nối brand_name, posting_purpose nếu có
            if brand_name:
                system_prompt += f"\n[Brand]: {brand_name}"
            if posting_purpose:
                system_prompt += f"\n[Posting Purpose]: {posting_purpose}"

            # Prompt user chỉ là prompt gốc, không cần nối context
            enhanced_prompt = prompt

            # Gửi yêu cầu tới OpenAI
            if (platform and platform.lower() == "youtube") or (platform_specific_data and (platform_specific_data.get("type", "").lower() == "youtube")):
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": enhanced_prompt}
                    ],
                    functions=functions,
                    function_call={"name": "generate_metadata"},
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=30,
                )
                # Lấy kết quả từ function_call
                args = response.choices[0].message.function_call.arguments
                try:
                    return json.loads(args)
                except Exception:
                    return {
                        "title": "Untitled",
                        "description": args,
                        "tags": [],
                        "privacy_status": "public",
                        "content_type": "regular",
                        "shorts_hashtags": []
                    }
            else:
                response = await client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": enhanced_prompt}
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=30,
                )
                return response.choices[0].message.content.strip()

        except Exception as e:
            raise RuntimeError(f"OpenAI error: {e}")
