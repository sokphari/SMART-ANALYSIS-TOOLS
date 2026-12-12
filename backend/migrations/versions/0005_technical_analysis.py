"""Persist versioned technical analysis configurations and results."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_technical_analysis"
down_revision = "0004_market_data_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "analysis_configurations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("configuration", sa.JSON(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "connection_id", "version", name="uq_analysis_config_owner_connection_version"),
    )
    op.create_index("ix_analysis_config_active", "analysis_configurations", ["user_id", "connection_id", "is_active"])
    op.create_table(
        "technical_analysis_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_symbol_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symbol", sa.String(length=48), nullable=False),
        sa.Column("analysis_timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("algorithm_version", sa.String(length=32), nullable=False),
        sa.Column("configuration_version", sa.Integer(), nullable=False),
        sa.Column("dataset_digest", sa.String(length=64), nullable=False),
        sa.Column("alignment", sa.String(length=32), nullable=False),
        sa.Column("analysis_status", sa.String(length=24), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_ta_runs_connection_symbol_time", "technical_analysis_runs", ["connection_id", "broker_symbol_id", "analysis_timestamp"])
    op.create_index("ix_ta_runs_status_created", "technical_analysis_runs", ["analysis_status", "created_at"])
    op.create_table(
        "technical_analysis_checkpoints",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_symbol_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False),
        sa.Column("timeframe", sa.String(length=8), nullable=False),
        sa.Column("last_closed_candle_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("last_closed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_revision_number", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("connection_id", "broker_symbol_id", "timeframe", name="uq_ta_checkpoint_identity"),
    )


def downgrade() -> None:
    op.drop_table("technical_analysis_checkpoints")
    op.drop_index("ix_ta_runs_status_created", table_name="technical_analysis_runs")
    op.drop_index("ix_ta_runs_connection_symbol_time", table_name="technical_analysis_runs")
    op.drop_table("technical_analysis_runs")
    op.drop_index("ix_analysis_config_active", table_name="analysis_configurations")
    op.drop_table("analysis_configurations")
