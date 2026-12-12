from app.core.redis import get_redis, cache_key


async def cache_get(namespace: str, key: str) -> str | None:
    return await get_redis().get(cache_key(namespace, key))


async def cache_set(namespace: str, key: str, value: str, ttl_seconds: int = 60) -> None:
    if ttl_seconds < 1:
        raise ValueError("Cache TTL must be at least one second")
    await get_redis().set(cache_key(namespace, key), value, ex=ttl_seconds)


async def cache_delete(namespace: str, key: str) -> None:
    await get_redis().delete(cache_key(namespace, key))
