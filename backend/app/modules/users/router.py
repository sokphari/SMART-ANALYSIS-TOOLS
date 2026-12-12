from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.dependencies import get_current_user, require_role
from app.modules.auth.schemas import ProfilePatch
from app.modules.auth.service import audit, require_csrf
from app.modules.users.models import User

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
async def get_profile(user: User = Depends(get_current_user)):
    return {"id": str(user.id), "name": user.name, "email": user.email, "roles": [role.name for role in user.roles]}


@router.patch("/me")
async def patch_profile(payload: ProfilePatch, request: Request, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    require_csrf(request)
    if payload.name is not None:
        user.name = payload.name.strip()
    db.add(audit(request, user, "user.profile_updated", "user", str(user.id)))
    await db.commit()
    return {"id": str(user.id), "name": user.name, "email": user.email}


@router.get("")
async def list_users(limit: int = Query(default=50, ge=1, le=100), offset: int = Query(default=0, ge=0), _: User = Depends(require_role("ADMIN")), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(User).order_by(User.created_at.desc()).offset(offset).limit(limit + 1))).all()
    has_more = len(rows) > limit
    items = rows[:limit]
    return {"items": [{"id": str(user.id), "name": user.name, "email": user.email, "is_active": user.is_active} for user in items], "next_offset": offset + limit if has_more else None, "has_more": has_more}
