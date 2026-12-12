import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.core.redis import get_redis
from app.main import app
from app.modules.users.models import Role


class FakeRedis:
    def __init__(self):
        self.counts = {}

    async def incr(self, key):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key, ttl):
        return True


@pytest_asyncio.fixture
async def auth_client(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as session:
        session.add_all([Role(name="TRADER", description="Trader role"), Role(name="ADMIN", description="Admin role")])
        await session.commit()

    async def override_db():
        async with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_redis] = lambda: FakeRedis()
    async def no_redis_publish(*args, **kwargs):
        return None
    monkeypatch.setattr("app.modules.auth.router.notify_session_revoked", no_redis_publish)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.mark.asyncio
async def test_registration_protects_profile_and_rotates_refresh(auth_client):
    client = auth_client
    response = await client.post("/api/v1/auth/register", json={"name": "Trader One", "email": "one@example.com", "password": "StrongPass123!"})
    assert response.status_code == 201, response.text
    assert response.json()["user"]["roles"] == ["TRADER"]
    old_refresh = client.cookies.get("smarttrade_refresh")
    assert old_refresh
    assert (await client.get("/api/v1/auth/me")).status_code == 200

    csrf = client.cookies.get("smarttrade_csrf")
    rotated = await client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": csrf})
    assert rotated.status_code == 200
    new_refresh = client.cookies.get("smarttrade_refresh")
    assert new_refresh and new_refresh != old_refresh

    client.cookies.set("smarttrade_refresh", old_refresh)
    reuse = await client.post("/api/v1/auth/refresh", headers={"X-CSRF-Token": client.cookies.get("smarttrade_csrf")})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "SESSION_REUSE_DETECTED"
    assert (await client.get("/api/v1/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_login_errors_are_generic_and_logout_requires_csrf(auth_client):
    client = auth_client
    await client.post("/api/v1/auth/register", json={"name": "Trader Two", "email": "two@example.com", "password": "StrongPass123!"})
    response = await client.post("/api/v1/auth/login", json={"email": "two@example.com", "password": "wrong-password"})
    assert response.status_code == 401, response.text
    assert response.json()["error"]["message"] == "Email or password is incorrect."
    login = await client.post("/api/v1/auth/login", json={"email": "two@example.com", "password": "StrongPass123!"})
    assert login.status_code == 200
    assert (await client.get("/api/v1/users")).status_code == 403
    assert (await client.post("/api/v1/auth/logout")).status_code == 403
    csrf = client.cookies.get("smarttrade_csrf")
    logout = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 200
    assert (await client.get("/api/v1/auth/me")).status_code == 401
