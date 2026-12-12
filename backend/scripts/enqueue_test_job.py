import asyncio
import uuid

from arq import create_pool
from arq.connections import RedisSettings

from app.core.config import get_settings


async def main():
    pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    try:
        job = await pool.enqueue_job("foundation_test_job", "phase-1", _job_id=f"phase1-test-{uuid.uuid4()}")
        print("Queued test job." if job else "A job with this id is already queued.")
    finally:
        await pool.aclose()


if __name__ == "__main__":
    asyncio.run(main())
