import pytest

from app.workers.tasks import foundation_test_job


@pytest.mark.asyncio
async def test_foundation_job_is_safe_and_repeatable():
    ctx = {"job_id": "test-1"}
    first = await foundation_test_job(ctx, "sample")
    second = await foundation_test_job(ctx, "sample")
    assert first == second == {"status": "complete", "value": "sample"}
