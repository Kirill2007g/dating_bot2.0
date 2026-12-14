from sqlalchemy import select, func
from sqlalchemy.orm import aliased, joinedload, selectinload
from sqlalchemy.exc import IntegrityError
from src.db.models import Action, User, ReactionType
from src.db.database import async_session

LIKES = (ReactionType.LIKE, ReactionType.LIKE_AND_MESSAGE)

def _pending(user_id: int):
    answer = aliased(Action)
    answered = (
        select(answer.id)
        .where(answer.from_user_id == user_id, answer.to_user_id == Action.from_user_id)
        .exists()
    )
    return (Action.to_user_id == user_id, Action.reaction.in_(LIKES), ~answered)


class ActionQueries:
    @classmethod
    async def add_action(cls, from_user_id: int, to_user_id: int,
                         reaction_type: ReactionType, message: str | None = None) -> bool:
        async with async_session() as session:
            session.add(Action(from_user_id=from_user_id, to_user_id=to_user_id,
                               reaction=reaction_type, message=message))
            try:
                await session.commit()
                return True
            except IntegrityError:          
                await session.rollback()
                return False

    @classmethod
    async def has_like(cls, from_user_id: int, to_user_id: int) -> bool:
        async with async_session() as session:
            stmt = select(Action.id).where(
                Action.from_user_id == from_user_id,
                Action.to_user_id == to_user_id,
                Action.reaction.in_(LIKES),
            ).limit(1)
            return await session.scalar(stmt) is not None

    @classmethod
    async def count_pending_likes(cls, user_id: int) -> int:
        async with async_session() as session:
            stmt = select(func.count()).select_from(Action).where(*_pending(user_id))
            return await session.scalar(stmt) or 0

    @classmethod
    async def get_next_pending_like(cls, user_id: int) -> Action | None:
        async with async_session() as session:
            stmt = (
                select(Action).where(*_pending(user_id))
                .options(joinedload(Action.from_user).selectinload(User.media))
                .order_by(Action.created_at).limit(1)
            )
            return (await session.execute(stmt)).scalar_one_or_none()