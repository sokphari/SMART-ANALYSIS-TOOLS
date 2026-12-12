"""Persist deterministic Phase 5 evaluations and candidate snapshots."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_strategy_evaluations"
down_revision = "0006_analysis_event_outbox"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "strategy_evaluations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_symbol_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("technical_analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("strategy_code", sa.String(48), nullable=False),
        sa.Column("strategy_version", sa.Integer(), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("analysis_run_id", "strategy_code", "strategy_version", name="uq_strategy_eval_analysis_strategy_version"),
    )
    op.create_index("ix_strategy_eval_owner_connection_time", "strategy_evaluations", ["user_id", "connection_id", "evaluated_at"])
    op.create_table(
        "trading_setups",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("evaluation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("strategy_evaluations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_symbol_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("technical_analysis_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("symbol", sa.String(48), nullable=False),
        sa.Column("strategy_code", sa.String(48), nullable=False),
        sa.Column("strategy_version", sa.Integer(), nullable=False),
        sa.Column("direction", sa.String(16), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("evaluation_id", name="uq_trading_setup_evaluation"),
    )
    op.create_index("ix_trading_setups_owner_status_time", "trading_setups", ["user_id", "status", "created_at"])
    op.create_index("ix_trading_setups_connection_symbol_time", "trading_setups", ["connection_id", "broker_symbol_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_trading_setups_connection_symbol_time", table_name="trading_setups")
    op.drop_index("ix_trading_setups_owner_status_time", table_name="trading_setups")
    op.drop_table("trading_setups")
    op.drop_index("ix_strategy_eval_owner_connection_time", table_name="strategy_evaluations")
    op.drop_table("strategy_evaluations")
