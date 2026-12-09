import asyncio
from decimal import Decimal
import random

from sqlalchemy import insert
from src.db.database import async_session, engine
from src.db.models import MediaType, User, UserMedia
from pathlib import Path
import json

TOTAL = 100_000 #How many users to create
TG_ID_START = 100_000_000_0 #Starting Telegram ID for users
CHUNK = 2_000
POOL = json.loads(Path("media_pool.json").read_text())
NAMES = {
    "male": ["Алексей", "Дмитрий", "Максим", "Иван", "Артем", "Никита", "Андрей", "Сергей",
             "Михаил", "Егор", "Владимир", "Денис", "Кирилл", "Павел", "Роман", "Олег",
             "Данил", "Илья", "Тимур", "Евгений"],
    "female": ["Анна", "Мария", "Екатерина", "Ольга", "Дарья", "Алина", "Виктория", "Полина",
               "Анастасия", "Юлия", "Ксения", "Елена", "София", "Валерия", "Милана", "Ева",
               "Диана", "Алиса", "Вероника", "Татьяна"],
}

CITIES = ["Одесса", "Киев", "Харьков", "Днепр", "Львов", "Москва", "Санкт-Петербург", "Минск"]
CITY_WEIGHTS = [40, 20, 8, 8, 6, 8, 6, 4]

INTERESTS = ["путешествия", "кино", "спорт", "музыку", "книги", "готовить", "горы", "море",
             "играть в игры", "танцы", "фотографию", "кофе", "собак", "котов", "йогу"]
INTROS = ["Люблю", "Увлекаюсь:", "Обожаю", "Не могу жить без"]

def make_description() -> str:
    a, b = random.sample(INTERESTS, 2)
    return f"{random.choice(INTROS)} {a} и {b}. Ищу общение и, возможно, что-то большее."

def make_user(i: int) -> tuple[dict, str]:
    gender = random.choice(["male", "female"])
    roll = random.random()
    if roll < 0.90:
        looking_for = "looking_for_female" if gender == "male" else "looking_for_male"
    elif roll < 0.95:
        looking_for = f"looking_for_{gender}"
    else:
        looking_for = "looking_for_any"
    row = {
        "tg_id": TG_ID_START + i,
        "name": random.choice(NAMES[gender]),
        "age": min(60, max(16, int(random.gauss(28, 6)))),
        "gender": f"gender_{gender}",
        "city": random.choices(CITIES, CITY_WEIGHTS)[0],
        "description": make_description(),
        "looking_for": looking_for,
        "rating": Decimal(str(round(random.uniform(1, 8), 4))),
    }
    return row, gender


async def fill():
    engine.echo = False
    for start in range(0, TOTAL, CHUNK):
        users, genders = [], {}
        for i in range(start, min(start + CHUNK, TOTAL)):
            row, g = make_user(i)
            users.append(row)
            genders[row["tg_id"]] = g

        async with async_session() as session:
            result = await session.execute(insert(User).returning(User.id, User.tg_id), users)
            media_rows = []
            for user_id, tg_id in result.all():
                photos = random.sample(POOL[genders[tg_id]], k=random.choice([1, 1, 2, 3]))
                media_rows += [
                    {"user_id": user_id, "media_type": MediaType.PHOTO, "file_id": file_id}
                    for file_id in photos
                ]
            await session.execute(insert(UserMedia), media_rows)
            await session.commit()
        print(f"{min(start + CHUNK, TOTAL)}/{TOTAL}")

    


if __name__ == "__main__":
    asyncio.run(fill())