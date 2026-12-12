import asyncio

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_session_factory
from app.modules.users.models import Permission, Role

ROLE_PERMISSIONS = {
    "ADMIN": ["users:read", "users:manage", "settings:manage", "system:manage"],
    "TRADER": ["analysis:read", "journal:manage", "settings:manage"],
    "VIEWER": ["analysis:read"],
}


async def seed() -> None:
    async with get_session_factory()() as db:
        async with db.begin():
            for permission_name in sorted({p for items in ROLE_PERMISSIONS.values() for p in items}):
                permission = await db.scalar(select(Permission).where(Permission.name == permission_name))
                if permission is None:
                    permission = Permission(name=permission_name, description=permission_name.replace(":", " "))
                    db.add(permission)
            await db.flush()
            for role_name, permission_names in ROLE_PERMISSIONS.items():
                role = await db.scalar(select(Role).options(selectinload(Role.permissions)).where(Role.name == role_name))
                if role is None:
                    role = Role(name=role_name, description=f"{role_name.title()} workspace role", permissions=[])
                    db.add(role)
                role.permissions = list((await db.scalars(select(Permission).where(Permission.name.in_(permission_names)))).all())
    print("Seed complete (idempotent roles and permissions).")


if __name__ == "__main__":
    asyncio.run(seed())
