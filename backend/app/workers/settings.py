from arq import cron
from arq.connections import RedisSettings

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.workers.tasks import foundation_test_job, process_analysis_outbox

logger = configure_logging()


async def startup(ctx: dict):
    from app.core.database import configure_database

    configure_database()
    logger.info("worker.startup")


async def shutdown(ctx: dict):
    from app.core.database import close_database

    await close_database()
    logger.info("worker.shutdown")


settings = get_settings()


class WorkerSettings:
    functions = [foundation_test_job, process_analysis_outbox]
    cron_jobs = [cron(process_analysis_outbox, second={0, 10, 20, 30, 40, 50}, unique=True)]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(settings.redis_url)
    max_jobs = 10
    max_tries = 3
    job_timeout = 60
    keep_result = 3600
    keep_result_forever = False
