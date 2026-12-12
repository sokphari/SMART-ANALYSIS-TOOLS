"""Add identity, preferences, refresh session and audit tables."""
from alembic import op

from app.core.database import Base
from app.modules.users import models  # noqa: F401

revision = "0002_identity_auth"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create only the Phase 1 identity/auth tables. The metadata also contains
    # later-phase models because Alembic imports the complete application model
    # registry; creating all metadata here would pre-create tables owned by
    # later migrations and make those migrations fail with DuplicateTableError.
    tables = (
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "user_settings",
        "refresh_sessions",
        "audit_logs",
    )
    Base.metadata.create_all(bind=op.get_bind(), tables=[Base.metadata.tables[name] for name in tables])


def downgrade() -> None:
    # Development rollback only. Never downgrade production without a reviewed
    # data-preservation plan.
    for name in ("audit_logs", "refresh_sessions", "user_settings", "user_roles", "role_permissions", "users", "permissions", "roles"):
        Base.metadata.tables[name].drop(bind=op.get_bind(), checkfirst=True)
