"""Add durable idempotent technical-analysis event delivery."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_analysis_event_outbox"
down_revision = "0005_technical_analysis"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "technical_analysis_runs",
        sa.Column("supersedes_run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("technical_analysis_runs.id", ondelete="SET NULL")),
    )
    op.create_index("ix_ta_runs_supersedes", "technical_analysis_runs", ["supersedes_run_id"])
    op.create_table(
        "analysis_event_outbox",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("event_key", sa.String(64), nullable=False),
        sa.Column("connection_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_connections.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker_symbol_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("broker_symbols.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_event_id", sa.String(128), nullable=False),
        sa.Column("event_type", sa.String(48), nullable=False),
        sa.Column("symbol", sa.String(48), nullable=False),
        sa.Column("timeframe", sa.String(8), nullable=False),
        sa.Column("candle_open_time", sa.DateTime(timezone=True)),
        sa.Column("candle_revision", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(16), nullable=False, server_default="PENDING"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(240)),
        sa.Column("claimed_at", sa.DateTime(timezone=True)),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("event_key", name="uq_analysis_event_outbox_event_key"),
    )
    op.create_index("ix_analysis_event_outbox_pending", "analysis_event_outbox", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_analysis_event_outbox_pending", table_name="analysis_event_outbox")
    op.drop_table("analysis_event_outbox")
    op.drop_index("ix_ta_runs_supersedes", table_name="technical_analysis_runs")
    op.drop_column("technical_analysis_runs", "supersedes_run_id")
