"""Add candle lifecycle tracking and auditable broker corrections."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_market_data_engine"
down_revision = "0003_mt5_bridge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Migration 0003 creates this table from the current ORM metadata. On a
    # fresh database that metadata already contains these columns, so add only
    # columns that are genuinely missing from older/partial databases.
    inspector = sa.inspect(op.get_bind())
    existing_columns = {column["name"] for column in inspector.get_columns("market_candles")}
    if "lifecycle_status" not in existing_columns:
        op.add_column("market_candles", sa.Column("lifecycle_status", sa.String(length=16), nullable=False, server_default="FORMING"))
    if "revision_number" not in existing_columns:
        op.add_column("market_candles", sa.Column("revision_number", sa.Integer(), nullable=False, server_default="0"))
    if "data_source" not in existing_columns:
        op.add_column("market_candles", sa.Column("data_source", sa.String(length=16), nullable=False, server_default="mt5"))
    op.execute("UPDATE market_candles SET lifecycle_status = CASE WHEN is_complete THEN 'CLOSED' ELSE 'FORMING' END")
    if not inspector.has_table("market_candle_revisions"):
        op.create_table(
            "market_candle_revisions",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("candle_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("market_candles.id", ondelete="CASCADE"), nullable=False),
            sa.Column("revision_number", sa.Integer(), nullable=False),
            sa.Column("prior_payload", sa.JSON(), nullable=False),
            sa.Column("corrected_payload", sa.JSON(), nullable=False),
            sa.Column("source_event_id", sa.String(length=128), nullable=False),
            sa.Column("corrected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.UniqueConstraint("candle_id", "revision_number", name="uq_market_candle_revision_number"),
        )
    index_names = {index["name"] for index in sa.inspect(op.get_bind()).get_indexes("market_candle_revisions")}
    if "ix_market_candle_revisions_candle_time" not in index_names:
        op.create_index("ix_market_candle_revisions_candle_time", "market_candle_revisions", ["candle_id", "corrected_at"])


def downgrade() -> None:
    op.drop_index("ix_market_candle_revisions_candle_time", table_name="market_candle_revisions")
    op.drop_table("market_candle_revisions")
    op.drop_column("market_candles", "data_source")
    op.drop_column("market_candles", "revision_number")
    op.drop_column("market_candles", "lifecycle_status")
