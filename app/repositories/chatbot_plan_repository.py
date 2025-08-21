from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from typing import List, Optional
import uuid

from app.models.chatbot_plan import ChatbotPlan
from app.models.chatbot_service import ChatbotService
from app.dto.chatbot_plan_dto import ChatbotPlanCreate, ChatbotPlanUpdate

class ChatbotPlanRepository:
    @staticmethod
    async def create_plan(db: AsyncSession, data: ChatbotPlanCreate) -> ChatbotPlan:
        service_ids = data.service_ids
        plan_data = data.dict(exclude={'service_ids'})
        
        plan = ChatbotPlan(**plan_data)
        
        if service_ids:
            services_result = await db.execute(select(ChatbotService).filter(ChatbotService.id.in_(service_ids)))
            services = services_result.scalars().all()
            plan.services = services

        db.add(plan)
        await db.commit()
        await db.refresh(plan)
        return plan

    @staticmethod
    async def get_plan(db: AsyncSession, plan_id: uuid.UUID) -> Optional[ChatbotPlan]:
        result = await db.execute(
            select(ChatbotPlan)
            .options(selectinload(ChatbotPlan.services))
            .filter(ChatbotPlan.id == plan_id)
        )
        return result.scalars().first()

    @staticmethod
    async def get_all_plans(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[ChatbotPlan]:
        result = await db.execute(
            select(ChatbotPlan)
            .options(selectinload(ChatbotPlan.services))
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def update_plan(db: AsyncSession, plan_id: uuid.UUID, data: ChatbotPlanUpdate) -> Optional[ChatbotPlan]:
        result = await db.execute(select(ChatbotPlan).filter(ChatbotPlan.id == plan_id))
        plan = result.scalars().first()

        if not plan:
            return None

        update_data = data.dict(exclude_unset=True)
        
        if 'service_ids' in update_data:
            service_ids = update_data.pop('service_ids')
            services_result = await db.execute(select(ChatbotService).filter(ChatbotService.id.in_(service_ids)))
            services = services_result.scalars().all()
            plan.services = services

        for key, value in update_data.items():
            setattr(plan, key, value)
            
        await db.commit()
        await db.refresh(plan)
        return plan

    @staticmethod
    async def delete_plan(db: AsyncSession, plan_id: uuid.UUID) -> bool:
        result = await db.execute(select(ChatbotPlan).filter(ChatbotPlan.id == plan_id))
        plan = result.scalars().first()
        if plan:
            await db.delete(plan)
            await db.commit()
            return True
        return False 