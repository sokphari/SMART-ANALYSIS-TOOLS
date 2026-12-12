import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Request, Response
from redis.asyncio import Redis
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.redis import get_redis
from app.core.security import new_csrf_token, new_refresh_token, token_digest, verify_password, hash_password, make_access_token, utc_aware
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import ChangePasswordIn, LoginIn, RegisterIn
from app.modules.auth.service import audit, authenticate, create_user, issue_session, rate_limit, require_csrf, notify_session_revoked
from app.modules.users.models import RefreshSession, User

router = APIRouter(prefix="/auth", tags=["authentication"])


def set_auth_cookies(response: Response, access: str, refresh: str, csrf: str) -> None:
    settings = get_settings()
    common = {"secure": settings.cookie_secure, "samesite": "strict", "path": "/"}
    response.set_cookie(settings.access_cookie_name, access, max_age=settings.jwt_access_token_minutes * 60, httponly=True, **common)
    response.set_cookie(settings.refresh_cookie_name, refresh, max_age=settings.jwt_refresh_token_days * 86400, httponly=True, **common)
    response.set_cookie(settings.csrf_cookie_name, csrf, max_age=settings.jwt_refresh_token_days * 86400, httponly=False, **common)


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    for name in (settings.access_cookie_name, settings.refresh_cookie_name, settings.csrf_cookie_name):
        response.delete_cookie(name, path="/", secure=settings.cookie_secure, httponly=name != settings.csrf_cookie_name, samesite="strict")


def serialize_user(user: User) -> dict:
    return {"id": str(user.id), "name": user.name, "email": user.email, "roles": [role.name for role in user.roles]}


@router.post("/register", status_code=201)
async def register(payload: RegisterIn, request: Request, response: Response, db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    client_host = request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")
    await rate_limit(redis, f"auth:register:{client_host}")
    user = await create_user(db, payload.name, str(payload.email), payload.password)
    access, refresh, _ = await issue_session(db, user)
    csrf = new_csrf_token()
    db.add(audit(request, user, "auth.register", "user", str(user.id)))
    await db.commit()
    set_auth_cookies(response, access, refresh, csrf)
    return {"user": serialize_user(user)}


@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    client_host = request.headers.get("x-real-ip") or (request.client.host if request.client else "unknown")
    await rate_limit(redis, f"auth:login:{client_host}")
    user = await authenticate(db, str(payload.email), payload.password)
    access, refresh, _ = await issue_session(db, user)
    csrf = new_csrf_token()
    db.add(audit(request, user, "auth.login", "user", str(user.id)))
    await db.commit()
    set_auth_cookies(response, access, refresh, csrf)
    return {"user": serialize_user(user)}


@router.post("/refresh")
async def refresh(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    raw = request.cookies.get(get_settings().refresh_cookie_name)
    if not raw:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    row = await db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_digest(raw)).with_for_update())
    now = datetime.now(timezone.utc)
    if not row:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    if row.revoked_at:
        await db.execute(update(RefreshSession).where(RefreshSession.family_id == row.family_id, RefreshSession.revoked_at.is_(None)).values(revoked_at=now))
        await db.commit()
        await notify_session_revoked(row.user_id)
        clear_auth_cookies(response)
        raise AppError(401, "SESSION_REUSE_DETECTED", "Session expired. Please sign in again.")
    if utc_aware(row.expires_at) <= now:
        row.revoked_at = now
        await db.commit()
        await notify_session_revoked(row.user_id)
        clear_auth_cookies(response)
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    user = await db.get(User, row.user_id)
    if not user or not user.is_active:
        row.revoked_at = now
        await db.commit()
        clear_auth_cookies(response)
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    new_raw = new_refresh_token()
    child = RefreshSession(family_id=row.family_id, user_id=row.user_id, token_hash=token_digest(new_raw), expires_at=now + timedelta(days=get_settings().jwt_refresh_token_days))
    db.add(child)
    await db.flush()
    row.revoked_at, row.replaced_by_id = now, child.id
    access = make_access_token(str(user.id), str(child.id))
    csrf = new_csrf_token()
    db.add(audit(request, user, "auth.refresh", "session", str(child.id)))
    await db.commit()
    await notify_session_revoked(user.id, rotated=True)
    set_auth_cookies(response, access, new_raw, csrf)
    return {"user": serialize_user(user)}


@router.post("/logout")
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    refresh_raw = request.cookies.get(get_settings().refresh_cookie_name)
    if refresh_raw:
        row = await db.scalar(select(RefreshSession).where(RefreshSession.token_hash == token_digest(refresh_raw)))
        if row:
            await db.execute(update(RefreshSession).where(RefreshSession.family_id == row.family_id, RefreshSession.revoked_at.is_(None)).values(revoked_at=datetime.now(timezone.utc)))
            db.add(audit(request, await db.get(User, row.user_id), "auth.logout", "user", str(row.user_id)))
            await db.commit()
    clear_auth_cookies(response)
    if refresh_raw and row:
        await notify_session_revoked(row.user_id)
    return {"status": "logged_out"}

@router.get("/me")
async def me(user: User = Depends(get_current_user)):
    return {"user": serialize_user(user)}


@router.post("/change-password")
async def change_password(payload: ChangePasswordIn, request: Request, response: Response, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    if not await run_in_threadpool(verify_password, payload.current_password, user.password_hash):
        raise AppError(400, "PASSWORD_INVALID", "Current password is incorrect.")
    if payload.current_password == payload.new_password:
        raise AppError(400, "PASSWORD_UNCHANGED", "Choose a different password.")
    user.password_hash = await run_in_threadpool(hash_password, payload.new_password)
    await db.execute(update(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None)).values(revoked_at=datetime.now(timezone.utc)))
    db.add(audit(request, user, "auth.password_changed", "user", str(user.id)))
    await db.commit()
    await notify_session_revoked(user.id)
    clear_auth_cookies(response)
    return {"status": "password_changed_sign_in_again"}


@router.get("/sessions")
async def sessions(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(RefreshSession).where(RefreshSession.user_id == user.id, RefreshSession.revoked_at.is_(None), RefreshSession.expires_at > datetime.now(timezone.utc)).order_by(RefreshSession.created_at.desc()))).all()
    return {"items": [{"id": str(row.id), "created_at": row.created_at, "expires_at": row.expires_at} for row in rows]}


@router.delete("/sessions/{session_id}", status_code=204)
async def revoke_session(session_id: uuid.UUID, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    row = await db.get(RefreshSession, session_id)
    if not row or row.user_id != user.id:
        raise AppError(404, "SESSION_NOT_FOUND", "Session not found.")
    row.revoked_at = datetime.now(timezone.utc)
    db.add(audit(request, user, "auth.session_revoked", "session", str(session_id)))
    await db.commit()
    await notify_session_revoked(user.id)
