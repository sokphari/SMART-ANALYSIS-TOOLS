"""Shared versioned configuration loading for API and worker callers."""

from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.technical_analysis.domain.models import AnalysisConfig
from app.modules.technical_analysis.infrastructure.models import AnalysisConfiguration


def make_config(value: dict, version: int) -> AnalysisConfig:
    return AnalysisConfig(
        version=version,
        swing_left_bars=int(value.get("swing_left_bars", 3)),
        swing_right_bars=int(value.get("swing_right_bars", 3)),
        equal_level_ticks=int(value.get("equal_level_ticks", 2)),
        minimum_fvg_ticks=int(value.get("minimum_fvg_ticks", 1)),
        mss_atr_multiplier=Decimal(str(value.get("mss_atr_multiplier", "1.0"))),
        ema_periods=tuple(int(period) for period in value.get("ema_periods", [20, 50, 200])),
        rsi_period=int(value.get("rsi_period", 14)),
        atr_period=int(value.get("atr_period", 14)),
    )


async def load_config(connection_id, user_id, db: AsyncSession):
    row = await db.scalar(
        select(AnalysisConfiguration)
        .where(
            AnalysisConfiguration.connection_id == connection_id,
            AnalysisConfiguration.user_id == user_id,
            AnalysisConfiguration.is_active.is_(True),
        )
        .order_by(AnalysisConfiguration.version.desc())
    )
    if row:
        return make_config(row.configuration, row.version), row.version, row.configuration
    default = {
        "swing_left_bars": 3,
        "swing_right_bars": 3,
        "equal_level_ticks": 2,
        "minimum_fvg_ticks": 1,
        "mss_atr_multiplier": "1.0",
        "ema_periods": [20, 50, 200],
        "rsi_period": 14,
        "atr_period": 14,
    }
    return make_config(default, 1), 1, default
