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
        platform_specific_data: Optional[Dict] = None,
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
        """
        try:
            # Tăng cường prompt với context
            enhanced_prompt = prompt
            if platform:
                enhanced_prompt = f"Create content for {platform} platform. {enhanced_prompt}"
            if brand_name:
                enhanced_prompt = f"Content for brand: {brand_name}. {enhanced_prompt}"

            if platform_specific_data:
                if isinstance(platform_specific_data, dict):
                    platform_specific_data_str = ", ".join(
                        f"{key}: {value}" for key, value in platform_specific_data.items()
                    )
                    enhanced_prompt = (
                        f"Here are some platform specific instructions: {platform_specific_data_str}. "
                        f"{enhanced_prompt}"
                    )
                else:
                    enhanced_prompt = (
                        f"Here are some platform specific instructions: {platform_specific_data}. "
                        f"{enhanced_prompt}"
                    )

            # System prompt mặc định
            system_prompt = (
                "Bạn là một chuyên gia sáng tạo nội dung cho video marketing và mạng xã hội. "
                "Bạn luôn viết nội dung ngắn gọn, súc tích, thu hút, dễ lan truyền (viral) và phù hợp từng nền tảng. "
                "Bạn sử dụng markdown để trình bày nội dung cho dễ đọc."
            )

            # Điều kiện dựa trên platform_specific_data.post_format
            if platform_specific_data and isinstance(platform_specific_data, dict):
                post_format = platform_specific_data.get("type", "").lower()
                duration = platform_specific_data.get("duration", "").lower()
                call_to_action = platform_specific_data.get("call_to_action", "")
                hashtags = platform_specific_data.get("hashtags", [])

                if post_format in ["reel", "facebook", "shorts"]:
                    system_prompt += (
                        " Khi post_format là reel, bạn hãy tạo video script phù hợp với nội dung, "
                        "gồm mô tả visual, overlay text và voiceover. Nội dung cần ngắn gọn, thu hút và phù hợp video ngắn.chỉ cần 1-2 dòng thôi"
                    )

                elif post_format == "youtube":
                    system_prompt += (
                        " Khi post_format là youtube, bạn hãy tạo tiêu đề hấp dẫn (title), phần mô tả nội dung chi tiết (description) và danh sách thẻ tag liên quan.phù hợp với nội dung đăng của youtube"
                    )

                elif post_format == "facebook":
                    system_prompt += (
                        " Khi post_format là facebook, bạn hãy viết caption lôi cuốn, thêm emoji nếu phù hợp, đoạn mô tả súc tích, và hashtag đi kèm.phù hợp với nội dung đăng của facebook page để bán sản phẩm"
                    )

                if call_to_action:
                    system_prompt += f" Kết thúc nội dung bằng lời kêu gọi hành động như: \"{call_to_action}\"."

                if hashtags:
                    hashtag_str = " ".join(hashtags)
                    system_prompt += f" Các hashtag nên bao gồm: {hashtag_str}."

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
