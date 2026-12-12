import asyncio
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.main import app
from app.modules.users.models import User


def test_authenticated_websocket_heartbeat():
    if os.getenv("RUN_SERVICE_INTEGRATION") != "1":
        pytest.skip("authenticated WebSocket checks run against live Compose services")

    settings = get_settings()
    email = f"ws-{uuid.uuid4().hex}@example.com"
    password = "StrongPass123!"
    base_url = "https://testserver" if settings.cookie_secure else "http://testserver"

    try:
        with TestClient(app, base_url=base_url) as client:
            registered = client.post(
                "/api/v1/auth/register",
                json={"name": "WebSocket Test", "email": email, "password": password},
            )
            assert registered.status_code == 201, registered.text
            assert client.get("/api/v1/auth/sessions").status_code == 200

            with client.websocket_connect("/ws/v1/realtime") as socket:
                connected = socket.receive_json()
                assert connected["event"] == "system.status"
                socket.send_json({"event": "system.ping", "version": 1, "data": {}})
                pong = socket.receive_json()
                assert pong["event"] == "system.pong"

            csrf = client.cookies.get(settings.csrf_cookie_name)
            refreshed = client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
            assert refreshed.status_code == 200, refreshed.text

            csrf = client.cookies.get(settings.csrf_cookie_name)
            logged_out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
            assert logged_out.status_code == 200, logged_out.text

            logged_in = client.post(
                "/api/v1/auth/login", json={"email": email, "password": password}
            )
            assert logged_in.status_code == 200, logged_in.text
    finally:
        async def remove_test_user():
            engine = create_async_engine(settings.database_url, poolclass=NullPool)
            factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
            async with factory() as db:
                user = await db.scalar(select(User).where(User.email == email))
                if user:
                    await db.delete(user)
                    await db.commit()
            await engine.dispose()

        asyncio.run(remove_test_user())
