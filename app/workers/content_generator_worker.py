import asyncio
from datetime import datetime, timezone
from typing import List

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.database.database import async_session
from app.models.platform_post import PlatformPost
from app.models.post import Post
from app.services.openai_service import OpenAIService

CHECK_INTERVAL_SECONDS = 60  # quét mỗi phút


async def _generate_for_platform_post(pp: PlatformPost, db) -> None:
    """Gọi OpenAI sinh nội dung cho một PlatformPost."""
    try:
        # Lấy bài post gốc
        post: Post | None = await db.get(Post, pp.post_id)
        if not post or not post.prompt_for_content:
            pp.status = "failed"
            return

        pp.status = "generating"
        await db.flush()

        generated = await OpenAIService.generate_content(
            prompt=post.prompt_for_content,
            brand_name=post.brand_name,
            platform_specific_data=pp.platform_specific_data,
        )
        pp.generated_content = generated
        pp.status = "ready"
    except Exception as e:  # noqa: BLE001
        pp.status = "failed"
        pp.generated_content = f"Error: {e}"


async def worker_loop() -> None:
    """Vòng lặp chính: quét bản ghi cần sinh nội dung."""
    while True:
        async with async_session() as db:
            try:
                now = datetime.utcnow()
                stmt = select(PlatformPost).where(
                    PlatformPost.status == "scheduled",
                    PlatformPost.scheduled_at != None,  # noqa: E711
                    PlatformPost.scheduled_at <= now,
                )
                result = await db.execute(stmt)
                to_process: List[PlatformPost] = result.scalars().all()

                for pp in to_process:
                    await _generate_for_platform_post(pp, db)

                await db.commit()
            except SQLAlchemyError:
                await db.rollback()
            except Exception:
                # log if necessary
                pass

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


def run() -> None:
    """Entry point cho process riêng."""
    asyncio.run(worker_loop())


if __name__ == "__main__":
    run()
