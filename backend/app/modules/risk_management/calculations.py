"""Decimal-safe, simulation-only trade-planning calculations.

Values supplied to this module are not trusted broker values. The result is a
preview and can never imply final risk approval.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any


class CalculationError(ValueError):
    """Invalid or internally inconsistent preview inputs."""


def _tick_round(value: Decimal, tick: Decimal, rounding: str) -> Decimal:
    return (value / tick).to_integral_value(rounding=rounding) * tick


def _is_tick_aligned(value: Decimal, tick: Decimal) -> bool:
    return value % tick == 0


def _fmt(value: Decimal | None) -> str | None:
    if value is None:
        return None
    return format(value, "f")


def _volume_down(raw: Decimal, minimum: Decimal, step: Decimal) -> Decimal:
    if raw < minimum:
        return Decimal("0")
    return minimum + ((raw - minimum) / step).to_integral_value(rounding=ROUND_FLOOR) * step


def calculate_preview(data: dict[str, Any]) -> dict[str, Any]:
    """Calculate illustrative levels and size; always leave final validation pending."""
    direction = data["direction"]
    if direction not in {"BUY", "SELL"}:
        raise CalculationError("direction must be BUY or SELL")
    d = {key: value for key, value in data.items() if isinstance(value, Decimal)}
    for key, value in d.items():
        if not value.is_finite():
            raise CalculationError(f"{key} must be finite")

    required_positive = (
        "bid", "ask", "point_size", "tick_size", "tick_value_loss", "tick_value_profit",
        "volume_min", "volume_max", "volume_step", "balance", "equity", "risk_percent",
    )
    for key in required_positive:
        if d[key] <= 0:
            raise CalculationError(f"{key} must be positive")
    if d["ask"] < d["bid"]:
        raise CalculationError("ask must not be below bid")
    if d["volume_max"] < d["volume_min"]:
        raise CalculationError("volume_max must be at least volume_min")

    basis = d["equity"] if data["risk_basis"] == "equity" else d["balance"]
    budget = basis * d["risk_percent"] / Decimal("100")
    if data.get("max_money_risk") is not None:
        if data["max_money_risk"] <= 0:
            raise CalculationError("max_money_risk must be positive when specified")
        budget = min(budget, data["max_money_risk"])

    bid, ask, tick = d["bid"], d["ask"], d["tick_size"]
    if not _is_tick_aligned(bid, tick) or not _is_tick_aligned(ask, tick):
        raise CalculationError("bid and ask must be aligned to the supplied tick size")
    entry_method = data["entry_method"]
    if entry_method == "MARKET_ESTIMATE":
        entry = ask if direction == "BUY" else bid
    elif entry_method == "ZONE_MIDPOINT":
        lower, upper = d.get("zone_lower"), d.get("zone_upper")
        if lower is None or upper is None or lower <= 0 or upper < lower:
            raise CalculationError("a valid analytical zone is required for ZONE_MIDPOINT")
        entry = _tick_round((lower + upper) / Decimal("2"), tick, ROUND_HALF_UP)
    elif entry_method in {"LIMIT_CANDIDATE", "STOP_CANDIDATE", "CUSTOM"}:
        entry = d.get("custom_entry")
        if entry is None or entry <= 0:
            raise CalculationError("custom_entry is required for the selected entry method")
    else:
        raise CalculationError("unsupported entry method")

    if not _is_tick_aligned(entry, tick):
        raise CalculationError("entry price is not aligned to the supplied tick size")
    if entry_method == "LIMIT_CANDIDATE" and not (
        entry < ask if direction == "BUY" else entry > bid
    ):
        raise CalculationError("limit candidate is on the wrong side of the current quote")
    if entry_method == "STOP_CANDIDATE" and not (
        entry > ask if direction == "BUY" else entry < bid
    ):
        raise CalculationError("stop candidate is on the wrong side of the current quote")

    stop_method = data["stop_method"]
    buffer = d.get("stop_buffer", Decimal("0"))
    if buffer < 0:
        raise CalculationError("stop_buffer cannot be negative")
    if stop_method in {"STRUCTURAL", "ZONE_INVALIDATION", "CUSTOM"}:
        reference = d.get("stop_reference")
        if reference is None or reference <= 0:
            raise CalculationError("stop_reference is required for the selected stop method")
        stop = reference - buffer if direction == "BUY" else reference + buffer
        if stop_method == "CUSTOM":
            stop = reference
    elif stop_method == "ATR":
        atr_value, multiplier = d.get("atr_value"), d.get("atr_multiplier")
        if atr_value is None or multiplier is None or atr_value <= 0 or multiplier <= 0:
            raise CalculationError("positive ATR and multiplier are required")
        stop = entry - atr_value * multiplier if direction == "BUY" else entry + atr_value * multiplier
    else:
        raise CalculationError("unsupported stop method")
    stop = _tick_round(stop, tick, ROUND_FLOOR if direction == "BUY" else ROUND_CEILING)
    if (direction == "BUY" and stop >= entry) or (direction == "SELL" and stop <= entry):
        raise CalculationError("stop loss must be beyond the entry in the loss direction")

    risk_distance = abs(entry - stop)
    target_method = data["target_method"]
    if target_method == "FIXED_RR":
        target_rr = d.get("target_rr")
        if target_rr is None or target_rr <= 0:
            raise CalculationError("target_rr must be positive")
        target = entry + risk_distance * target_rr if direction == "BUY" else entry - risk_distance * target_rr
        target = _tick_round(target, tick, ROUND_CEILING if direction == "BUY" else ROUND_FLOOR)
    elif target_method == "CUSTOM":
        target = d.get("custom_target")
        if target is None or target <= 0 or not _is_tick_aligned(target, tick):
            raise CalculationError("custom_target must be positive and tick aligned")
        target_rr = abs(target - entry) / risk_distance
    else:
        raise CalculationError("unsupported target method")
    if (direction == "BUY" and target <= entry) or (direction == "SELL" and target >= entry):
        raise CalculationError("take profit must be beyond entry in the reward direction")
    if direction == "BUY" and (stop >= bid or target <= bid):
        raise CalculationError("BUY stop/target must follow Bid trigger conventions")
    if direction == "SELL" and (stop <= ask or target >= ask):
        raise CalculationError("SELL stop/target must follow Ask trigger conventions")

    stops_level = data.get("stops_level_points")
    stops_check = "UNKNOWN"
    if stops_level is not None:
        if stops_level < 0:
            raise CalculationError("stops_level_points cannot be negative")
        minimum_distance = Decimal(stops_level) * d["point_size"]
        stop_from_trigger = bid - stop if direction == "BUY" else stop - ask
        target_from_trigger = target - bid if direction == "BUY" else ask - target
        if stop_from_trigger < minimum_distance or target_from_trigger < minimum_distance:
            raise CalculationError("stop or target violates the supplied broker stops level")
        stops_check = "PASS"

    stop_distance_ticks = risk_distance / tick
    loss_per_lot = stop_distance_ticks * d["tick_value_loss"]
    commission = d.get("commission_per_lot_round_turn")
    slippage = d.get("slippage_points")
    costs_known = commission is not None and slippage is not None
    if commission is not None and commission < 0:
        raise CalculationError("commission cannot be negative")
    if slippage is not None and slippage < 0:
        raise CalculationError("slippage_points cannot be negative")
    spread = (ask - bid) / d["point_size"]
    max_spread = d.get("maximum_spread_points")
    spread_pass = max_spread is not None and max_spread > 0 and spread <= max_spread

    cost_per_lot = None
    position = None
    estimated_loss = None
    if costs_known:
        slippage_cost = (
            slippage * d["point_size"] / tick * d["tick_value_loss"] * Decimal("2")
        )
        cost_per_lot = commission + slippage_cost
        raw_volume = budget / (loss_per_lot + cost_per_lot)
        position = _volume_down(raw_volume, d["volume_min"], d["volume_step"])
        position = min(position, d["volume_max"], d.get("maximum_volume", d["volume_max"]))
        position = _volume_down(position, d["volume_min"], d["volume_step"])
        if position >= d["volume_min"]:
            estimated_loss = position * (loss_per_lot + cost_per_lot)
        else:
            position = None

    gross_reward_per_lot = abs(target - entry) / tick * d["tick_value_profit"]
    gross_rr = abs(target - entry) / risk_distance
    net_rr = None
    if position is not None and cost_per_lot is not None:
        total_loss = position * (loss_per_lot + cost_per_lot)
        net_reward = position * gross_reward_per_lot - position * cost_per_lot
        if total_loss > 0 and net_reward > 0:
            net_rr = net_reward / total_loss

    checks = [
        {"check": "INPUT_PRICES_VALID", "status": "PASS"},
        {"check": "RISK_BUDGET_VALID", "status": "PASS"},
        {"check": "BROKER_CALCULATION_VERIFIED", "status": "UNKNOWN"},
        {"check": "COMMISSION_AND_SLIPPAGE_KNOWN", "status": "PASS" if costs_known else "UNKNOWN"},
        {"check": "SPREAD_LIMIT_CONFIGURED", "status": "PASS" if spread_pass else ("FAIL" if max_spread is not None and max_spread > 0 else "UNKNOWN")},
        {"check": "BROKER_STOPS_LEVEL", "status": stops_check},
        {"check": "MARGIN_VALID", "status": "UNKNOWN"},
        {"check": "DAILY_RISK_VALID", "status": "UNKNOWN"},
        {"check": "DRAWDOWN_VALID", "status": "UNKNOWN"},
        {"check": "EXPOSURE_VALID", "status": "UNKNOWN"},
        {"check": "TECHNICAL_SETUP_VALID", "status": "UNKNOWN"},
        {"check": "SETUP_NOT_EXPIRED", "status": "UNKNOWN"},
    ]
    hard_failure = (
        (max_spread is not None and max_spread > 0 and not spread_pass)
        or position is None and costs_known
    )
    status = "BLOCKED" if hard_failure else "PENDING"
    reasons = [
        "Inputs are user supplied and are not verified broker/account data.",
        "Broker OrderCalcProfit and OrderCalcMargin have not been integrated.",
        "Account freshness, margin, daily loss, drawdown and open exposure are unavailable.",
        "Phase 5 setup invalidation and expiration evidence is not available in this workspace.",
    ]
    if not costs_known:
        reasons.append("Commission and slippage assumptions are required before size can be estimated.")
    if costs_known and position is None:
        reasons.append("Minimum broker volume exceeds the supplied risk budget.")
    if max_spread is None:
        reasons.append("Maximum spread is not configured; spread validation is unknown.")
    if stops_level is None:
        reasons.append("Broker stops level was not supplied; minimum price distances are unknown.")

    return {
        "source": "user_supplied_simulation",
        "verified": False,
        "direction": direction,
        "account_currency": data["account_currency"].strip().upper(),
        "account_denomination": data["account_denomination"],
        "risk_basis": data["risk_basis"].upper(),
        "risk_budget": _fmt(budget),
        "entry_method": entry_method,
        "entry_price": _fmt(entry),
        "stop_method": stop_method,
        "stop_loss": _fmt(stop),
        "stop_distance": _fmt(risk_distance),
        "target_method": target_method,
        "take_profit": _fmt(target),
        "gross_risk_reward": _fmt(gross_rr),
        "net_risk_reward": _fmt(net_rr),
        "spread_points": _fmt(spread),
        "commission_and_slippage_per_lot": _fmt(cost_per_lot),
        "position_size": _fmt(position),
        "estimated_total_loss": _fmt(estimated_loss),
        "margin_required": None,
        "estimated_net_profit": None,
        "risk_status": status,
        "validation": checks,
        "missing_requirements": reasons,
        "execution_mode": "MANUAL_ONLY",
        "trade_execution_enabled": False,
    }
