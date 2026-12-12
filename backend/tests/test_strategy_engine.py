from app.modules.strategies.engine import Decision, RuleState, SetupStatus, evaluate_strategy, list_strategies


def analysis_result(*, source="mt5", data_quality="VALID", structures=None, events=None):
    structures = structures or {"H4": "BULLISH", "H1": "BULLISH", "M15": "RANGING"}
    events = events or {}
    frames = {}
    for timeframe, structure in structures.items():
        frames[timeframe] = {
            "structure": structure,
            "analysis_status": "COMPLETED",
            "data_quality": "VALID",
            "zones": [],
            "events": events.get(timeframe, []),
        }
    return {
        "symbol": "TEST",
        "source": source,
        "analysis_status": "COMPLETED",
        "analysis_timestamp": "2026-01-01T12:00:00+00:00",
        "data_quality": data_quality,
        "market_data_freshness": "FRESH",
        "market_analysis_freshness": "FRESH",
        "alignment": "BULLISH_ALIGNMENT",
        "timeframes": frames,
    }


def event(kind, direction, timestamp, evidence=None):
    return {"id": f"{kind}-{direction}-{timestamp}", "kind": kind, "direction": direction, "timestamp": timestamp, "evidence": evidence or {}}


def test_all_five_strategies_are_registered_and_default_is_limited():
    strategies = list_strategies()
    assert len(strategies) == 5
    assert [item["code"] for item in strategies if item["enabled_by_default"]] == ["BOS_FVG_RETEST"]


def test_simulated_or_incomplete_data_is_blocked_for_each_strategy():
    for strategy in ("BOS_FVG_RETEST", "CHOCH_REVERSAL", "LIQUIDITY_SWEEP_MSS", "TREND_CONTINUATION", "SUPPORT_RESISTANCE_REJECTION"):
        result = evaluate_strategy(strategy, analysis_result(source="simulated"))
        assert result.setup_status == SetupStatus.BLOCKED
        assert result.decision == Decision.UNAVAILABLE
        assert result.direction == "NEUTRAL"
        assert result.trade_execution_enabled is False


def test_stale_symbol_quote_blocks_directional_candidate():
    source = analysis_result()
    source["market_data_freshness"] = "STALE"
    result = evaluate_strategy("TREND_CONTINUATION", source)
    assert result.setup_status == SetupStatus.BLOCKED
    assert result.decision == Decision.UNAVAILABLE


def test_old_analysis_run_blocks_directional_candidate():
    source = analysis_result()
    source["market_analysis_freshness"] = "STALE"
    result = evaluate_strategy("TREND_CONTINUATION", source)
    assert result.setup_status == SetupStatus.BLOCKED
    assert result.decision == Decision.UNAVAILABLE


def test_missing_phase_four_retest_link_is_unknown_not_confirmed():
    source = analysis_result(events={"H1": [event("BOS", "BULLISH", "2026-01-01T10:00:00+00:00")]})
    source["timeframes"]["H1"]["zones"] = [{"id": "fvg-1", "kind": "FVG_BULLISH", "status": "OPEN", "created_at": "2026-01-01T09:00:00+00:00"}]
    result = evaluate_strategy("BOS_FVG_RETEST", source)
    assert result.decision == Decision.WAIT
    assert result.setup_status == SetupStatus.MONITORING
    assert any(rule.rule_id == "fvg.association" and rule.state == RuleState.UNKNOWN for rule in result.rules)
    assert result.risk_validation == "PENDING"
    assert result.execution_readiness == "NOT_READY"


def test_sweep_must_precede_later_mss():
    source = analysis_result(events={"H1": [
        event("MSS", "BULLISH", "2026-01-01T10:00:00+00:00"),
        event("LIQUIDITY_SWEEP", "BULLISH", "2026-01-01T11:00:00+00:00"),
    ]})
    source["timeframes"]["H1"]["zones"] = [{"id": "liq-1", "kind": "SELL_SIDE_LIQUIDITY", "status": "OPEN", "created_at": "2026-01-01T09:00:00+00:00"}]
    result = evaluate_strategy("LIQUIDITY_SWEEP_MSS", source)
    assert result.decision == Decision.WAIT
    mss_rule = next(rule for rule in result.rules if rule.rule_id == "structure.mss_after_sweep")
    assert mss_rule.state == RuleState.FAIL


def test_mss_without_sweep_cannot_be_counted_as_follow_through():
    source = analysis_result(events={"H1": [event("MSS", "BULLISH", "2026-01-01T10:00:00+00:00")]})
    result = evaluate_strategy("LIQUIDITY_SWEEP_MSS", source)
    mss_rule = next(rule for rule in result.rules if rule.rule_id == "structure.mss_after_sweep")
    assert mss_rule.state == RuleState.PENDING


def test_sweep_confirmation_must_follow_the_mss_event():
    source = analysis_result(events={
        "H1": [event("LIQUIDITY_SWEEP", "BULLISH", "2026-01-01T10:00:00+00:00"), event("MSS", "BULLISH", "2026-01-01T11:00:00+00:00")],
        "M15": [event("CANDLE_PATTERN", "BULLISH", "2026-01-01T10:45:00+00:00", {"pattern": "HAMMER"})],
    })
    source["timeframes"]["H1"]["zones"] = [{"id": "liq-1", "kind": "SELL_SIDE_LIQUIDITY", "status": "OPEN", "created_at": "2026-01-01T09:00:00+00:00"}]
    result = evaluate_strategy("LIQUIDITY_SWEEP_MSS", source)
    confirmation = next(rule for rule in result.rules if rule.rule_id == "confirmation.closed_candle")
    assert confirmation.state == RuleState.PENDING


def test_trend_continuation_requires_confirmation_after_local_structure_event():
    source = analysis_result(events={"M15": [
        event("CANDLE_PATTERN", "BULLISH", "2026-01-01T10:01:00+00:00", {"pattern": "HAMMER"}),
        event("BOS", "BULLISH", "2026-01-01T10:02:00+00:00"),
    ]})
    result = evaluate_strategy("TREND_CONTINUATION", source)
    confirmation = next(rule for rule in result.rules if rule.rule_id == "confirmation.closed_candle")
    assert result.decision == Decision.WAIT
    assert confirmation.state == RuleState.PENDING


def test_future_events_after_analysis_cutoff_are_not_visible_to_strategy():
    source = analysis_result(events={"M15": [
        event("BOS", "BULLISH", "2026-01-01T11:00:00+00:00"),
        event("CANDLE_PATTERN", "BULLISH", "2026-01-01T12:01:00+00:00", {"pattern": "HAMMER"}),
    ]})
    source["analysis_timestamp"] = "2026-01-01T12:00:00+00:00"
    result = evaluate_strategy("TREND_CONTINUATION", source)
    assert result.decision == Decision.WAIT
    confirmation = next(rule for rule in result.rules if rule.rule_id == "confirmation.closed_candle")
    assert confirmation.state == RuleState.PENDING


def test_bullish_and_bearish_trend_continuation_candidates_are_technical_only():
    for direction, structure in (("BULLISH", "BULLISH"), ("BEARISH", "BEARISH")):
        source = analysis_result(
            structures={"H4": structure, "H1": structure, "M15": "RANGING"},
            events={"M15": [
                event("BOS", direction, "2026-01-01T10:00:00+00:00"),
                event("CANDLE_PATTERN", direction, "2026-01-01T10:15:00+00:00", {"pattern": "HAMMER" if direction == "BULLISH" else "SHOOTING_STAR"}),
            ]},
        )
        result = evaluate_strategy("TREND_CONTINUATION", source)
        assert result.direction == direction
        assert result.decision == (Decision.BUY_CANDIDATE if direction == "BULLISH" else Decision.SELL_CANDIDATE)
        assert result.setup_status == SetupStatus.TECHNICALLY_CONFIRMED
        assert result.risk_validation == "PENDING"
        assert result.execution_readiness == "NOT_READY"
        assert result.entry_price is result.stop_loss is result.take_profit is result.position_size is None
        assert result.trade_execution_enabled is False
