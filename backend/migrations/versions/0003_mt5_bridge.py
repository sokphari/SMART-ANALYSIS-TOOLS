"""Add owner-scoped MT5 bridge and market data tables."""
from alembic import op
from app.core.database import Base
from app.modules.users import models as user_models  # noqa: F401
from app.modules.mt5.infrastructure import models as mt5_models  # noqa: F401

revision = "0003_mt5_bridge"
down_revision = "0002_identity_auth"
branch_labels = None
depends_on = None

TABLES = (
    "broker_connections", "bridge_credentials", "broker_accounts", "account_snapshots",
    "symbols", "broker_symbols", "symbol_specifications", "market_candles",
    "synchronization_checkpoints", "bridge_heartbeats", "ingestion_events",
)

def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), tables=[Base.metadata.tables[name] for name in TABLES])

def downgrade() -> None:
    for name in reversed(TABLES):
        Base.metadata.tables[name].drop(bind=op.get_bind(), checkfirst=True)
