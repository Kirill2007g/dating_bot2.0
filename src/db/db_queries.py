import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, delete, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from src.checksclasses.dictionaries import (ALLOWED_FIELDS, _MEDIA_TYPE_MAP,
                                            GENDER_MAP, PROFILE_FIELDS)
from src.db.database import async_session
from src.db.models import Action, CityMapping, Payment, User, UserMedia

log = logging.getLogger(__name__)


def _media_rows(user_id: int, media_list: list[dict]) -> list[UserMedia]:
    return [
        UserMedia(user_id=user_id,
                  media_type=_MEDIA_TYPE_MAP[m["media_type"]],
                  file_id=m["file_id"])
        for m in media_list
    ]


class UserQueries:
    @classmethod
    async def save_user_in_db(cls, fsm_data) -> bool:
        tg_id = fsm_data.get("tg_id")
        fields = {key: fsm_data.get(key) for key in PROFILE_FIELDS}
        media_list = fsm_data.get("user_media_list", [])

        async with async_session() as session:
            try:
                user = await session.scalar(select(User).where(User.tg_id == tg_id))
                if user:
                    for field, value in fields.items():
                        setattr(user, field, value)
                    await session.execute(delete(UserMedia).where(UserMedia.user_id == user.id))
                    session.add_all(_media_rows(user.id, media_list))
                else:
                    user = User(tg_id=tg_id, **fields)
                    session.add(user)
                    await session.flush()
                    session.add_all(_media_rows(user.id, media_list))
                await session.commit()
                return True
            except Exception:
                await session.rollback()
                log.exception("save_user_in_db failed")
                return False

    @classmethod
    async def update_media(cls, tg_id: int, media_list: list[dict]):
        async with async_session() as session:
            user_id = await session.scalar(select(User.id).where(User.tg_id == tg_id))
            if user_id is None:
                return
            await session.execute(delete(UserMedia).where(UserMedia.user_id == user_id))
            session.add_all(_media_rows(user_id, media_list))
            await session.commit()

    @classmethod
    async def update_value(cls, tg_id: int, field: str, value: str | int):
        if field not in ALLOWED_FIELDS or not value:
            return False
        if field == "age":
            value = int(value)
        async with async_session() as session:
            await session.execute(update(User).where(User.tg_id == tg_id).values(**{field: value}))
            await session.commit()
        return True

    @classmethod
    async def get_profile(cls, tg_id: int) -> User | None:
        async with async_session() as session:
            return await session.scalar(
                select(User).where(User.tg_id == tg_id).options(selectinload(User.media))
            )

    @classmethod
    async def get_user_id(cls, tg_id: int) -> int | None:
        async with async_session() as session:
            return await session.scalar(select(User.id).where(User.tg_id == tg_id))

    @classmethod
    async def get_by_id(cls, user_id: int) -> User | None:
        async with async_session() as session:
            return await session.scalar(
                select(User).where(User.id == user_id).options(selectinload(User.media))
            )

    @classmethod
    async def delete_self(cls, tg_id: int) -> bool:
        try:
            async with async_session() as session:
                await session.execute(delete(User).where(User.tg_id == tg_id))
                await session.commit()
                return True
        except Exception:
            log.exception("delete_self failed for %s", tg_id)
            return False

    @classmethod
    async def grant_premium(cls, tg_id: int, days: int, charge_id: str, stars: int) -> datetime | None:
        async with async_session() as session:
            user = await session.scalar(select(User).where(User.tg_id == tg_id))
            if user is None:
                return None
            session.add(Payment(charge_id=charge_id, user_id=user.id, stars=stars, days=days))
            now = datetime.now(timezone.utc)
            base = user.premium_until if user.premium_until and user.premium_until > now else now
            user.premium_until = base + timedelta(days=days)
            try:
                await session.commit()
            except IntegrityError:
                await session.rollback()
                return None
            return user.premium_until

    @classmethod
    async def set_active(cls, tg_id: int, active: bool):
        async with async_session() as session:
            await session.execute(update(User).where(User.tg_id == tg_id).values(is_active=active))
            await session.commit()

    @classmethod
    async def set_banned(cls, tg_id: int, banned: bool) -> bool:
        async with async_session() as session:
            res = await session.execute(update(User).where(User.tg_id == tg_id).values(is_banned=banned))
            await session.commit()
            return res.rowcount > 0

    @classmethod
    async def banned_tg_ids(cls) -> list[int]:
        async with async_session() as session:
            return list((await session.scalars(select(User.tg_id).where(User.is_banned.is_(True)))).all())


async def get_profiles_limit(me: User, limit: int = 10) -> list[User]:
    now = datetime.now(timezone.utc)
    my_gender_key = "looking_for_" + me.gender.removeprefix("gender_")
    reacted = exists().where(Action.from_user_id == me.id, Action.to_user_id == User.id)
    conds = [
        User.id != me.id,
        ~reacted,
        User.city == me.city,
        User.age.between(me.age - 2, me.age + 2),
        or_(User.looking_for == "looking_for_any", User.looking_for == my_gender_key),
        User.is_active.is_(True),
        User.is_banned.is_(False),
    ]
    wanted = GENDER_MAP.get(me.looking_for)
    if wanted:
        conds.append(User.gender == wanted)
    stmt = (
        select(User).where(*conds).options(selectinload(User.media))
        .order_by(case((User.premium_until > now, 1), else_=0).desc(),
                  func.abs(User.age - me.age), User.rating.desc())
        .limit(limit)
    )
    async with async_session() as session:
        return list((await session.scalars(stmt)).all())


async def check_city_in_db(user_text: str) -> str | None:
    async with async_session() as session:
        return await session.scalar(
            select(CityMapping.resolved_name).where(CityMapping.user_input == user_text.strip().lower())
        )


async def save_in_city_mapping(user_input: str, resolved_name: str):
    stmt = (
        pg_insert(CityMapping)
        .values(user_input=user_input.strip().lower(), resolved_name=resolved_name)
        .on_conflict_do_nothing(index_elements=["user_input"])
    )
    async with async_session() as session:
        await session.execute(stmt)
        await session.commit()