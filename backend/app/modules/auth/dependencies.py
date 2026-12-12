import uuid
from datetime import datetime, timezone

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.security import decode_access_token, utc_aware
from app.core.config import get_settings
from app.modules.users.models import RefreshSession, User

bearer = HTTPBearer(auto_error=False)


async def get_current_user(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: AsyncSession = Depends(get_db)) -> User:
    token = credentials.credentials if credentials else request.cookies.get(get_settings().access_cookie_name)
    if not token:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    try:
        claims = decode_access_token(token)
        user_id, session_id = uuid.UUID(claims["sub"]), uuid.UUID(claims["sid"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.") from None
    session = await db.get(RefreshSession, session_id)
    now = datetime.now(timezone.utc)
    if not session or session.user_id != user_id or session.revoked_at or utc_aware(session.expires_at) <= now:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    user = await db.get(User, user_id)
    if not user or not user.is_active:
        raise AppError(401, "UNAUTHENTICATED", "Authentication required.")
    request.state.user_id = str(user.id)
    return user


def require_role(*allowed: str):
    async def dependency(user: User = Depends(get_current_user)) -> User:
        if not ({role.name for role in user.roles} & set(allowed)):
            raise AppError(403, "FORBIDDEN", "You do not have permission to perform this action.")
        return user
    return dependency
