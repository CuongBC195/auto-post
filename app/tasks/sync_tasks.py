import asyncio
import traceback
from sqlalchemy import select
from celery.utils.log import get_task_logger

from app.celery_app import celery_app
from app.database.database import async_session
from app.models.user import User
from app.services.api_data_service import ApiDataService
from app.services.product_component_service import ProductComponentService
from app.services.excel_service import ExcelService
from app.services.chatbot_service import ChatbotService
from app.services.chatbot_sync_service import ChatbotSyncService

logger = get_task_logger(__name__)

def _get_loop() -> asyncio.AbstractEventLoop:
    """Luôn dùng cùng event-loop mặc định của worker."""
    try:
        return asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop

@celery_app.task(name="scheduled_sync_from_api_and_export")
def scheduled_sync_from_api_and_export():
    """
    Celery task: Đồng bộ dữ liệu từ API, xuất Excel và đồng bộ với chatbots cho tất cả người dùng.
    """
    loop = _get_loop()
    try:
        return loop.run_until_complete(_scheduled_sync_from_api_and_export())
    except Exception as e:
        logger.error(f"Error in scheduled_sync_from_api_and_export: {e}", exc_info=True)
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

async def _scheduled_sync_from_api_and_export():
    """
    Hàm async thực hiện logic đồng bộ cho tất cả người dùng.
    """
    logger.info("Starting scheduled sync for all users.")
    successful_users = []
    failed_users = []

    async with async_session() as db:
        # Lấy người dùng cụ thể để đồng bộ
        user_id_to_sync = "c4cd8f65-5591-4977-aaea-87e5cc547325"
        stmt = select(User).where(User.id == user_id_to_sync, User.is_active == True)
        user = (await db.execute(stmt)).scalars().first()
        
        users = [user] if user else []

        logger.info(f"Found {len(users)} specific user(s) to sync.")

        for user in users:
            try:
                logger.info(f"Processing sync for user {user.email} (ID: {user.id})")

                # 1. Đồng bộ dữ liệu từ API, không trigger sync lẻ
                # BackgroundTasks không hoạt động trong Celery task, truyền None hoặc đối tượng giả
                await ApiDataService.sync_product_components_from_api(
                    db=db,
                    user_id=user.id,
                    background_tasks=None, # Không dùng background_tasks ở đây
                    current_user=user,
                    is_today=False,
                    sync_individually=False
                )
                logger.info(f"API data synced for user {user.email}")

                # 2. Lấy tất cả linh kiện sau khi đã đồng bộ
                all_components_response = await ProductComponentService.get_all_product_components(db, user_id=user.id, limit=100000)
                
                if all_components_response and all_components_response['data']:
                    logger.info(f"Found {len(all_components_response['data'])} components to export for user {user.email}")
                    
                    # 3. Xuất ra file Excel
                    excel_content = await ExcelService.export_product_components(db, all_components_response['data'])
                    logger.info(f"Excel file generated for user {user.email}")

                    # 4. Đồng bộ file Excel với các dịch vụ chatbot
                    await ChatbotService.sync_excel_import_to_mobile_store(excel_content, user)
                    await ChatbotSyncService.sync_excel_import_to_chatbot(db, user, excel_content)
                    logger.info(f"Chatbot sync completed for user {user.email}")
                else:
                    logger.info(f"No components to export for user {user.email}")
                
                successful_users.append(user.email)

            except Exception as e:
                logger.error(f"Failed to sync for user {user.email}: {e}", exc_info=True)
                failed_users.append({"email": user.email, "error": str(e)})
                # Không re-raise để task tiếp tục với user khác
    
    result = {
        "status": "completed",
        "successful_users": successful_users,
        "failed_users": failed_users,
        "summary": f"Sync completed. Success: {len(successful_users)}, Failed: {len(failed_users)}."
    }
    logger.info(result["summary"])
    return result
