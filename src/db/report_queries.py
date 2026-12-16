from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from src.db.database import async_session
from src.db.models import Report

REPORT_BAN_THRESHOLD = 5

class ReportQueries:
    @classmethod
    async def add(cls, from_id: int, to_id: int, reason: str) -> int | None:
        async with async_session() as session:
            session.add(Report(from_user_id=from_id, to_user_id=to_id, reason=reason))
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                return None
            return await session.scalar(
                select(func.count()).select_from(Report).where(Report.to_user_id == to_id))