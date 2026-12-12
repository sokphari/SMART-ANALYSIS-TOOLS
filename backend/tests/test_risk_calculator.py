from decimal import Decimal as D

import pytest

from app.modules.risk_management.calculations import CalculationError, calculate_preview


def base(**updates):
    value = {
        "direction": "BUY",
        "account_currency": "USD",
        "account_denomination": "STANDARD",
        "risk_basis": "equity",
        "balance": D("100"),
        "equity": D("100"),
        "risk_percent": D("1"),
        "max_money_risk": None,
        "bid": D("9.99"),
        "ask": D("10.00"),
        "point_size": D("0.01"),
        "tick_size": D("0.01"),
        "tick_value_loss": D("1"),
        "tick_value_profit": D("1"),
        "volume_min": D("0.01"),
        "volume_max": D("100"),
        "volume_step": D("0.01"),
        "maximum_volume": None,
        "stops_level_points": 0,
        "entry_method": "MARKET_ESTIMATE",
        "custom_entry": None,
        "zone_lower": None,
        "zone_upper": None,
        "stop_method": "CUSTOM",
        "stop_reference": D("9.90"),
        "stop_buffer": D("0"),
        "atr_value": None,
        "atr_multiplier": None,
        "target_method": "FIXED_RR",
        "target_rr": D("2"),
        "custom_target": None,
        "maximum_spread_points": D("2"),
        "commission_per_lot_round_turn": D("1"),
        "slippage_points": D("0"),
    }
    value.update(updates)
    return value


def test_buy_preview_uses_decimal_risk_budget_and_rounds_volume_down():
    result = calculate_preview(base())
    assert D(result["risk_budget"]) == D("1")
    assert result["entry_price"] == "10.00"
    assert result["stop_loss"] == "9.90"
    assert result["take_profit"] == "10.20"
    assert result["gross_risk_reward"] == "2"
    assert result["position_size"] == "0.09"
    assert D(result["estimated_total_loss"]) <= D(result["risk_budget"])
    assert result["risk_status"] == "PENDING"
    assert result["trade_execution_enabled"] is False


def test_sell_preview_is_directionally_symmetric():
    result = calculate_preview(base(
        direction="SELL", bid=D("10"), ask=D("10.01"),
        stop_reference=D("10.10"),
    ))
    assert result["entry_price"] == "10"
    assert result["stop_loss"] == "10.10"
    assert result["take_profit"] == "9.80"
    assert result["gross_risk_reward"] == "2"


def test_fixed_money_limit_uses_more_restrictive_risk_budget():
    result = calculate_preview(base(max_money_risk=D("0.5")))
    assert result["risk_budget"] == "0.5"
    assert result["position_size"] == "0.04"


def test_nonstandard_volume_grid_is_anchored_at_broker_minimum():
    result = calculate_preview(base(
        risk_percent=D("33"), tick_value_loss=D("100"), tick_value_profit=D("100"),
        volume_min=D("0.03"), volume_max=D("1"), volume_step=D("0.02"),
        commission_per_lot_round_turn=D("0"),
    ))
    assert result["position_size"] == "0.03"


def test_unknown_costs_leave_size_unknown_and_status_pending():
    result = calculate_preview(base(commission_per_lot_round_turn=None, slippage_points=None))
    assert result["position_size"] is None
    assert result["net_risk_reward"] is None
    assert result["risk_status"] == "PENDING"


def test_minimum_volume_exceeding_budget_blocks():
    result = calculate_preview(base(volume_min=D("0.1"), volume_step=D("0.1")))
    assert result["position_size"] is None
    assert result["risk_status"] == "BLOCKED"
    assert any("Minimum broker volume" in reason for reason in result["missing_requirements"])


def test_spread_above_configured_limit_blocks():
    result = calculate_preview(base(maximum_spread_points=D("0.5")))
    assert result["risk_status"] == "BLOCKED"


def test_limit_candidate_must_be_below_ask_for_buy():
    result = calculate_preview(base(
        entry_method="LIMIT_CANDIDATE", custom_entry=D("9.95"), stop_reference=D("9.85")
    ))
    assert result["entry_price"] == "9.95"
    with pytest.raises(CalculationError, match="wrong side"):
        calculate_preview(base(entry_method="LIMIT_CANDIDATE", custom_entry=D("10.01")))


def test_atr_stop_and_zone_midpoint_align_to_tick():
    result = calculate_preview(base(
        entry_method="ZONE_MIDPOINT", zone_lower=D("9.98"), zone_upper=D("10.01"),
        stop_method="ATR", stop_reference=None, atr_value=D("0.1"), atr_multiplier=D("1.5"),
    ))
    assert result["entry_price"] == "10.00"
    assert result["stop_loss"] == "9.85"


def test_invalid_stop_direction_is_rejected():
    with pytest.raises(CalculationError, match="loss direction"):
        calculate_preview(base(stop_reference=D("10.10")))


def test_buy_stop_must_be_beyond_bid_trigger_not_only_below_ask_entry():
    with pytest.raises(CalculationError, match="Bid trigger"):
        calculate_preview(base(stop_reference=D("9.99")))


def test_simulation_preview_never_returns_final_risk_approval():
    result = calculate_preview(base(maximum_spread_points=None))
    assert result["source"] == "user_supplied_simulation"
    assert result["verified"] is False
    assert result["risk_status"] != "PASSED"
    assert "UNKNOWN" in {check["status"] for check in result["validation"]}
