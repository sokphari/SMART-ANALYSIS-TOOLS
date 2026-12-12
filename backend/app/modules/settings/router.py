from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import AppError
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import SettingsPatch
from app.modules.auth.service import audit, require_csrf
from app.modules.users.models import User, UserSettings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings(user: User = Depends(get_current_user)):
    row = user.settings
    if row is None:
        raise AppError(500, "SETTINGS_MISSING", "User settings are unavailable.")
    return {k: getattr(row, k) for k in ("timezone", "language", "theme", "default_symbol", "default_timeframe")}


@router.patch("")
async def patch_settings(payload: SettingsPatch, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    if user.settings is None:
        user.settings = UserSettings()
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(user.settings, key, value)
    db.add(audit(request, user, "settings.updated", "user_settings", str(user.id)))
    await db.commit()
    return {k: getattr(user.settings, k) for k in ("timezone", "language", "theme", "default_symbol", "default_timeframe")}
