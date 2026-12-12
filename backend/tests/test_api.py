import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import app

client = TestClient(app)


def test_liveness_includes_request_id():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-request-id"]


def test_validation_error_is_consistent():
    response = client.post("/api/v1/auth/login", json={"email": "bad", "password": ""})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_phase5_strategy_routes_require_authentication():
    response = client.get("/api/v1/strategies")
    assert response.status_code == 401


def test_unknown_strategy_is_a_client_error(monkeypatch):
    import uuid
    from types import SimpleNamespace
    from app.core.database import get_db
    from app.modules.auth.dependencies import get_current_user

    async def fake_user():
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_db():
        yield None

    monkeypatch.setitem(app.dependency_overrides, get_current_user, fake_user)
    monkeypatch.setitem(app.dependency_overrides, get_db, fake_db)
    response = client.post(
        "/api/v1/strategies/evaluate",
        cookies={"smarttrade_csrf": "test-token"},
        headers={"X-CSRF-Token": "test-token"},
        json={"connection_id": str(uuid.uuid4()), "symbol": "XAUUSDc", "strategy_code": "DOES_NOT_EXIST"},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNKNOWN_STRATEGY"


def test_risk_preview_api_is_simulation_and_never_passes(monkeypatch):
    import uuid
    from types import SimpleNamespace
    from app.modules.auth.dependencies import get_current_user

    class FakeRedis:
        async def incr(self, key):
            return 1

        async def expire(self, key, seconds):
            return True

    async def fake_user():
        return SimpleNamespace(id=uuid.uuid4())

    monkeypatch.setitem(app.dependency_overrides, get_current_user, fake_user)
    monkeypatch.setattr("app.modules.risk_management.router.get_redis", lambda: FakeRedis())
    response = client.post(
        "/api/v1/risk/calculator/preview",
        cookies={"smarttrade_csrf": "preview-token"},
        headers={"X-CSRF-Token": "preview-token"},
        json={
            "direction": "BUY", "account_currency": "USD", "account_denomination": "STANDARD",
            "risk_basis": "equity", "balance": "100", "equity": "100", "risk_percent": "1",
            "bid": "9.99", "ask": "10", "point_size": "0.01", "tick_size": "0.01",
            "tick_value_loss": "1", "tick_value_profit": "1", "volume_min": "0.01",
            "volume_max": "100", "volume_step": "0.01", "entry_method": "MARKET_ESTIMATE",
            "stop_method": "CUSTOM", "stop_reference": "9.90", "target_method": "FIXED_RR",
            "target_rr": "2", "maximum_spread_points": "2",
            "commission_per_lot_round_turn": "1", "slippage_points": "0", "stops_level_points": 0,
        },
    )
    assert response.status_code == 200
    assert response.json()["source"] == "user_supplied_simulation"
    assert response.json()["risk_status"] == "PENDING"
    assert response.json()["trade_execution_enabled"] is False


def test_websocket_rejects_missing_authentication():
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/v1/realtime"):
            pass


def test_ready_reports_dependency_state(monkeypatch):
    from unittest.mock import AsyncMock
    monkeypatch.setattr("app.api.v1.health.database_is_ready", AsyncMock(return_value=False))
    monkeypatch.setattr("app.api.v1.health.redis_is_ready", AsyncMock(return_value=True))
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "services": {"database": "unavailable", "redis": "healthy"}}


def test_postgres_and_redis_integration_when_enabled():
    import os
    import pytest
    if os.getenv("RUN_SERVICE_INTEGRATION") != "1":
        pytest.skip("service integration checks run in CI or Compose")
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["services"] == {"database": "healthy", "redis": "healthy"}
