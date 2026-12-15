import redis.asyncio as aioredis
from src.config import settings

r = aioredis.Redis.from_url(settings.redis_url, decode_responses=True)