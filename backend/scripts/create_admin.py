import asyncio
import getpass

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select

from app.core.database import get_session_factory
from app.core.security import hash_password
from app.modules.users.models import AuditLog, Role, User, UserSettings


async def main():
    name = input("Administrator name: ").strip()
    if not name:
        raise SystemExit("Administrator name is required.")
    email = input("Administrator email: ").strip().lower()
    try:
        email = str(TypeAdapter(EmailStr).validate_python(email)).lower()
    except ValidationError:
        raise SystemExit("Enter a valid email address.") from None
    password = getpass.getpass("Administrator password (12+ characters): ")
    confirm = getpass.getpass("Confirm password: ")
    strong = len(password) >= 12 and any(c.islower() for c in password) and any(c.isupper() for c in password) and any(c.isdigit() for c in password) and any(not c.isalnum() for c in password)
    if not strong or password != confirm:
        raise SystemExit("Use 12+ characters with upper/lowercase, a number, a symbol, and matching entries.")
    async with get_session_factory()() as db:
        async with db.begin():
            existing_admin = await db.scalar(select(User.id).join(User.roles).where(Role.name == "ADMIN"))
            if existing_admin:
                raise SystemExit("An administrator is already initialized; use the approved admin management workflow.")
            exists = await db.scalar(select(User.id).where(User.email == email))
            if exists:
                raise SystemExit("That email already has an account.")
            role = await db.scalar(select(Role).where(Role.name == "ADMIN"))
            if role is None:
                raise SystemExit("Run the role seeder first: python -m scripts.seed")
            user = User(name=name, email=email, password_hash=hash_password(password), is_active=True, is_verified=True, roles=[role], settings=UserSettings())
            db.add(user)
            await db.flush()
            db.add(AuditLog(user_id=user.id, action="bootstrap.admin_created", resource_type="user", resource_id=str(user.id), metadata_json={}))
    print("Administrator created.")


if __name__ == "__main__":
    asyncio.run(main())
