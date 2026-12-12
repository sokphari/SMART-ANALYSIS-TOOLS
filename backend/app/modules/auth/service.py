import hmac
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Request
from starlette.concurrency import run_in_threadpool
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.security import hash_password, make_access_token, new_refresh_token, token_digest, verify_password
from app.core.redis import cache_key
from app.modules.users.models import AuditLog, RefreshSession, Role, User, UserSettings


def require_csrf(request: Request) -> None:
    cookie, header = request.cookies.get(get_settings().csrf_cookie_name), request.headers.get("x-csrf-token")
    if not cookie or not header or not hmac.compare_digest(cookie, header):
        raise AppError(403, "CSRF_INVALID", "Request verification failed.")


async def rate_limit(redis: Redis, key: str) -> None:
    key = cache_key("rate-limit", key)
    try:
        value = await redis.incr(key)
        if value == 1:
            await redis.expire(key, 60)
    except RedisError:
        raise AppError(503, "AUTH_RATE_LIMIT_UNAVAILABLE", "Authentication is temporarily unavailable.") from None
    if value > get_settings().rate_limit_auth_per_minute:
        raise AppError(429, "RATE_LIMITED", "Too many attempts. Try again shortly.")


async def create_user(db: AsyncSession, name: str, email: str, password: str) -> User:
    normalized_email = email.lower().strip()
    exists = await db.scalar(select(User.id).where(User.email == normalized_email))
    if exists:
        raise AppError(409, "EMAIL_UNAVAILABLE", "Unable to create an account with those details.")
    role = await db.scalar(select(Role).where(Role.name == "TRADER"))
    if role is None:
        raise AppError(503, "AUTH_NOT_INITIALIZED", "Account registration is temporarily unavailable.")
    hashed_password = await run_in_threadpool(hash_password, password)
    user = User(name=name.strip(), email=normalized_email, password_hash=hashed_password, roles=[role], settings=UserSettings())
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise AppError(409, "EMAIL_UNAVAILABLE", "Unable to create an account with those details.") from None
    return user


async def authenticate(db: AsyncSession, email: str, password: str) -> User:
    user = await db.scalar(select(User).where(User.email == email.lower().strip()))
    if not user:
        await run_in_threadpool(hash_password, password)
        raise AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    valid_password = await run_in_threadpool(verify_password, password, user.password_hash)
    if not valid_password or not user.is_active:
        raise AppError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    user.last_login_at = datetime.now(timezone.utc)
    return user


async def issue_session(db: AsyncSession, user: User) -> tuple[str, str, uuid.UUID]:
    settings = get_settings()
    refresh = new_refresh_token()
    session_id, family_id = uuid.uuid4(), uuid.uuid4()
    row = RefreshSession(id=session_id, family_id=family_id, user_id=user.id, token_hash=token_digest(refresh), expires_at=datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_days))
    db.add(row)
    await db.flush()
    return make_access_token(str(user.id), str(session_id)), refresh, session_id


def audit(request: Request, user: User | None, action: str, resource: str, resource_id: str | None = None) -> AuditLog:
    return AuditLog(user_id=user.id if user else None, action=action, resource_type=resource, resource_id=resource_id, request_id=getattr(request.state, "request_id", None), metadata_json={})


async def notify_session_revoked(user_id: uuid.UUID, rotated: bool = False) -> None:
    try:
        from app.modules.realtime.router import publish_user_event

        await publish_user_event(str(user_id), "system.session_revoked", {"status": "session_rotated" if rotated else "reauthenticate"})
    except Exception:
        import logging

        logging.getLogger("smarttrade").warning("websocket.revocation_notice_failed", extra={"user_id": str(user_id)})
