from fastapi import HTTPException, Request

from url_shortener.db.redis import redis_client

WINDOW_SECONDS = 60
MAX_REQUESTS = 10


async def rate_limit(request: Request) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"ratelimit:shorten:{client_ip}"

    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, WINDOW_SECONDS)

    if count > MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many requests, slow down")
