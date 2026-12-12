import asyncio
import os
import time
import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from arq import create_pool
from arq.connections import RedisSettings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.main import app
from app.modules.users.models import User
from app.modules.technical_analysis.infrastructure.models import AnalysisEventOutbox, AnalysisRun
from app.core import redis as redis_core


@pytest.fixture
def cleanup_test_users():
    emails: list[str] = []
    yield emails

    async def remove_users():
        engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as db:
            if emails:
                await db.execute(delete(User).where(User.email.in_(emails)))
                await db.commit()
        await engine.dispose()

    asyncio.run(remove_users())


@pytest.mark.skipif(
    os.getenv("RUN_SERVICE_INTEGRATION") != "1", reason="requires PostgreSQL and Redis from Compose"
)
def test_bridge_key_rotation_and_connection_ownership(cleanup_test_users):
    nonce = uuid.uuid4().hex
    # Earlier integration tests may have initialized Redis in a closed TestClient loop.
    redis_core._client = None
    with TestClient(app, base_url="http://localhost") as client:
        first_email = f"bridge-{nonce}@example.com"
        cleanup_test_users.append(first_email)
        response = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Bridge Test",
                "email": first_email,
                "password": "Strong-Test-Password-123!",
            },
        )
        assert response.status_code == 201
        csrf = client.cookies.get("smarttrade_csrf")
        headers = {"X-CSRF-Token": csrf}
        created = client.post(
            "/api/v1/mt5/connections",
            json={"name": "Integration demo", "symbols": ["XAUUSDc"]},
            headers=headers,
        )
        assert created.status_code == 201, created.text
        connection_id = created.json()["id"]
        credential = client.post(
            f"/api/v1/mt5/connections/{connection_id}/credentials", headers=headers
        )
        assert credential.status_code == 201
        first_key = credential.json()["api_key"]
        assert first_key.startswith("stb_")
        assert len(first_key) > 40

        payload = {
            "schema_version": 1,
            "connection_id": connection_id,
            "bridge_version": "test",
            "terminal_version": "test",
            "broker_server": "demo",
            "terminal_connected": True,
        }
        bridge_headers = {
            "Authorization": f"Bearer {first_key}",
            "X-Bridge-Timestamp": str(int(time.time())),
            "X-Request-ID": uuid.uuid4().hex,
        }
        accepted = client.post("/api/v1/mt5/handshake", json=payload, headers=bridge_headers)
        assert accepted.status_code == 200, accepted.text

        symbol_event = {
            "schema_version": 1,
            "connection_id": connection_id,
            "event_id": uuid.uuid4().hex,
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "symbols": [
                {
                    "broker_symbol": "XAUUSDc",
                    "canonical_symbol": "XAUUSDc",
                    "description": "Demo gold",
                    "base_currency": "XAU",
                    "profit_currency": "USD",
                    "margin_currency": "USD",
                    "digits": 2,
                    "point_size": "0.01",
                    "tick_size": "0.01",
                    "tick_value": "1",
                    "tick_value_profit": "1",
                    "tick_value_loss": "1",
                    "contract_size": "100",
                    "volume_min": "0.01",
                    "volume_max": "100",
                    "volume_step": "0.01",
                    "volume_limit": "0",
                    "stops_level": 0,
                    "freeze_level": 0,
                    "trade_mode": "FULL",
                    "calculation_mode": "CFD",
                    "sessions": [],
                }
            ],
        }
        symbol_response = client.post(
            "/api/v1/mt5/symbols",
            json=symbol_event,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert symbol_response.status_code == 200, symbol_response.text

        quote_event_id = uuid.uuid4().hex
        quote_event = {
            "schema_version": 1,
            "connection_id": connection_id,
            "event_id": quote_event_id,
            "delivery_mode": "snapshot",
            "quotes": [
                {
                    "symbol": "XAUUSDc",
                    "bid": "2000.00",
                    "ask": "2000.02",
                    "last": "2000.01",
                    "tick_time_epoch": int(time.time()),
                    "tick_time_msc": int(time.time() * 1000),
                    "tick_flags": 3,
                    "volume": "0",
                    "spread_price": "0.02",
                    "spread_points": "2",
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                }
            ],
        }
        quote_headers = {**bridge_headers, "X-Request-ID": uuid.uuid4().hex}
        quote_response = client.post("/api/v1/mt5/quotes", json=quote_event, headers=quote_headers)
        assert quote_response.status_code == 200, quote_response.text
        duplicate_quote = client.post(
            "/api/v1/mt5/quotes",
            json=quote_event,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert duplicate_quote.status_code == 200 and duplicate_quote.json()["duplicate"] is True
        older_quote = {
            **quote_event,
            "event_id": uuid.uuid4().hex,
            "quotes": [
                {
                    **quote_event["quotes"][0],
                    "bid": "1900.00",
                    "ask": "1900.02",
                    "last": "1900.01",
                    "spread_price": "0.02",
                    "spread_points": "2",
                    "tick_time_msc": quote_event["quotes"][0]["tick_time_msc"] - 1000,
                }
            ],
        }
        older_response = client.post(
            "/api/v1/mt5/quotes",
            json=older_quote,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert older_response.status_code == 200 and older_response.json()["stale_count"] == 1
        snapshot = client.get(f"/api/v1/market/snapshot?connection_id={connection_id}")
        assert snapshot.status_code == 200 and snapshot.json()["quotes"][0]["bid"] == "2000.00"
        quality = client.get(f"/api/v1/market/quality?connection_id={connection_id}")
        assert quality.status_code == 200
        assert quality.json()["availability"] == "LIVE"
        assert quality.json()["quality"] == "DEGRADED"
        assert quality.json()["timestamp_quality"] == "broker_time_unverified"
        assert (
            client.get(f"/api/v1/market/coverage?connection_id={connection_id}").status_code == 200
        )
        assert (
            client.get(
                f"/api/v1/market/readiness?connection_id={connection_id}&symbol=XAUUSDc&min_closed_bars=1"
            ).json()["status"]
            == "NOT_READY"
        )

        candle_event = {
            "schema_version": 1,
            "connection_id": connection_id,
            "event_id": uuid.uuid4().hex,
            "candles": [
                {
                    "symbol": "XAUUSDc",
                    "timeframe": "M15",
                    "broker_open_time": "2026-01-01T00:00:00",
                    "timestamp_quality": "broker_time_unverified",
                    "open": "2000",
                    "high": "2002",
                    "low": "1999",
                    "close": "2001",
                    "tick_volume": 42,
                    "real_volume": 0,
                    "spread": 2,
                    "is_complete": True,
                    "observed_at": datetime.now(timezone.utc).isoformat(),
                }
            ],
            "sync_progress": [
                {
                    "symbol": "XAUUSDc",
                    "timeframe": "M15",
                    "status": "COMPLETED",
                    "available_count": 1,
                    "synchronized_count": 1,
                    "target_count": 1,
                }
            ],
        }
        initial_candle_event_id = candle_event["event_id"]
        candle_response = client.post(
            "/api/v1/mt5/candles",
            json=candle_event,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert candle_response.status_code == 200, candle_response.text
        duplicate_candle = client.post(
            "/api/v1/mt5/candles",
            json=candle_event,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert duplicate_candle.status_code == 200 and duplicate_candle.json()["duplicate"] is True
        candle_event["event_id"] = uuid.uuid4().hex
        candle_event["candles"][0]["close"] = "2001.50"
        correction_event_id = candle_event["event_id"]
        upsert_response = client.post(
            "/api/v1/mt5/candles",
            json=candle_event,
            headers={**bridge_headers, "X-Request-ID": uuid.uuid4().hex},
        )
        assert upsert_response.status_code == 200, upsert_response.text

        async def check_analysis_outbox():
            engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                async with factory() as db:
                    return list(
                        (
                            await db.scalars(
                                select(AnalysisEventOutbox).where(
                                    AnalysisEventOutbox.connection_id == uuid.UUID(connection_id),
                                    AnalysisEventOutbox.source_event_id.in_(
                                        [initial_candle_event_id, correction_event_id]
                                    ),
                                )
                            )
                        ).all()
                    )
            finally:
                await engine.dispose()

        outbox_rows = asyncio.run(check_analysis_outbox())
        assert len(outbox_rows) == 3
        assert {row.event_type for row in outbox_rows} == {
            "market.candle.closed",
            "market.candle.corrected",
            "market.history.synced",
        }

        async def enqueue_and_wait_for_worker():
            pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
            engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False)
            try:
                await pool.enqueue_job(
                    "process_analysis_outbox", _job_id=f"ta-outbox-test-{uuid.uuid4()}"
                )
                for _ in range(100):
                    async with factory() as db:
                        statuses = list(
                            (
                                await db.scalars(
                                    select(AnalysisEventOutbox.status).where(
                                        AnalysisEventOutbox.connection_id
                                        == uuid.UUID(connection_id),
                                        AnalysisEventOutbox.source_event_id.in_(
                                            [initial_candle_event_id, correction_event_id]
                                        ),
                                    )
                                )
                            ).all()
                        )
                        runs = list(
                            (
                                await db.scalars(
                                    select(AnalysisRun.source).where(
                                        AnalysisRun.connection_id == uuid.UUID(connection_id),
                                    )
                                )
                            ).all()
                        )
                    if (
                        len(statuses) == 3
                        and all(status == "PROCESSED" for status in statuses)
                        and len(runs) == 3
                    ):
                        return statuses, runs
                    await asyncio.sleep(0.2)
                raise AssertionError("analysis outbox events were not processed by ARQ")
            finally:
                await engine.dispose()
                await pool.aclose()

        outbox_statuses, analysis_sources = asyncio.run(enqueue_and_wait_for_worker())
        assert len(outbox_statuses) == 3 and all(
            status == "PROCESSED" for status in outbox_statuses
        )
        assert analysis_sources == ["unavailable", "unavailable", "unavailable"]
        candles = client.get(
            f"/api/v1/market/candles?connection_id={connection_id}&symbol=XAUUSDc&timeframe=M15"
        )
        assert candles.status_code == 200 and candles.json()[0]["close"] == "2001.5000000000"
        assert candles.json()[0]["revision_number"] == 1
        assert candles.json()[0]["lifecycle_status"] == "CORRECTED"

        manual_analysis = client.post(
            "/api/v1/technical-analysis/run",
            json={"connection_id": connection_id, "symbol": "XAUUSDc", "timeframes": ["M15"]},
            headers=headers,
        )
        assert manual_analysis.status_code == 200, manual_analysis.text
        assert manual_analysis.json()["source"] == "unavailable"
        assert manual_analysis.json()["analysis_status"] == "INSUFFICIENT_DATA"
        assert manual_analysis.json()["strategy_status"] == "NOT_IMPLEMENTED"
        assert manual_analysis.json()["trade_execution_enabled"] is False
        saved_history = client.get(
            f"/api/v1/technical-analysis/history?connection_id={connection_id}&symbol=XAUUSDc"
        )
        assert saved_history.status_code == 200
        assert (
            saved_history.json()["items"][0]["analysis_id"] == manual_analysis.json()["analysis_id"]
        )
        api_alias = client.get(
            f"/api/v1/analysis/latest?connection_id={connection_id}&symbol=XAUUSDc"
        )
        assert api_alias.status_code == 200
        assert api_alias.json().get("analysis_id") == manual_analysis.json()["analysis_id"], api_alias.json()
        indicator_alias = client.get(
            f"/api/v1/analysis/indicators?connection_id={connection_id}&symbol=XAUUSDc&timeframe=M15"
        )
        assert indicator_alias.status_code == 200 and indicator_alias.json()["items"] == []
        config_alias = client.get(f"/api/v1/analysis/configuration?connection_id={connection_id}")
        assert config_alias.status_code == 200

        replacement = client.post(
            f"/api/v1/mt5/connections/{connection_id}/credentials/rotate", headers=headers
        )
        assert replacement.status_code == 201
        replay_headers = {**bridge_headers, "X-Request-ID": uuid.uuid4().hex}
        assert (
            client.post("/api/v1/mt5/handshake", json=payload, headers=replay_headers).status_code
            == 401
        )

        other_email = f"other-{nonce}@example.com"
        cleanup_test_users.append(other_email)
        other_response = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Other User",
                "email": other_email,
                "password": "Strong-Test-Password-456!",
            },
        )
        assert other_response.status_code == 201
        other_access_token = client.cookies.get("smarttrade_access")
        assert (
            client.get(
                f"/api/v1/mt5/connections/{connection_id}",
                headers={"Authorization": f"Bearer {other_access_token}"},
            ).status_code
            == 404
        )
