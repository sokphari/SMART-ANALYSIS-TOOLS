"""Pure strategy evaluation over persisted Phase 4 observations.

This module deliberately treats absent evidence as UNKNOWN/PENDING. It does not
calculate orders, financial levels, risk approval, or profitability.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any


class RuleState(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class SetupStatus(StrEnum):
    DETECTED = "DETECTED"
    MONITORING = "MONITORING"
    TECHNICALLY_CONFIRMED = "TECHNICALLY_CONFIRMED"
    INVALIDATED = "INVALIDATED"
    EXPIRED = "EXPIRED"
    BLOCKED = "BLOCKED"


class Decision(StrEnum):
    BUY_CANDIDATE = "BUY_CANDIDATE"
    SELL_CANDIDATE = "SELL_CANDIDATE"
    WAIT = "WAIT"
    NO_SETUP = "NO_SETUP"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class StrategyDefinition:
    code: str
    name: str
    version: int
    description: str
    timeframes: tuple[str, ...]
    experimental: bool = True


@dataclass(frozen=True, slots=True)
class RuleEvaluation:
    rule_id: str
    name: str
    required: bool
    state: RuleState
    expected: str
    observed: str | None
    explanation: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class StrategyEvaluation:
    symbol: str
    source: str
    analysis_id: str | None
    analysis_timestamp: str | None
    strategy: StrategyDefinition
    direction: str
    setup_status: SetupStatus
    decision: Decision
    rules: tuple[RuleEvaluation, ...]
    alignment: str
    risk_validation: str = "PENDING"
    execution_readiness: str = "NOT_READY"
    entry_price: None = None
    stop_loss: None = None
    take_profit: None = None
    position_size: None = None
    trade_execution_enabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["strategy"] = asdict(self.strategy)
        result["setup_status"] = self.setup_status.value
        result["decision"] = self.decision.value
        for rule, item in zip(self.rules, result["rules"], strict=True):
            item["state"] = rule.state.value
        required = [rule for rule in self.rules if rule.required]
        passed = sum(rule.state == RuleState.PASS for rule in required)
        result["conditions"] = {
            "passed": passed,
            "required": len(required),
            "failed": sum(rule.state == RuleState.FAIL for rule in required),
            "pending": sum(rule.state == RuleState.PENDING for rule in required),
            "unknown": sum(rule.state == RuleState.UNKNOWN for rule in required),
            "optional_passed": sum(
                rule.state == RuleState.PASS for rule in self.rules if not rule.required
            ),
            "completion": passed / len(required) if required else 0.0,
            "metric_description": "Required rule completion; not win probability or profitability.",
        }
        result["missing_conditions"] = [
            rule.name
            for rule in self.rules
            if rule.required and rule.state != RuleState.PASS
        ]
        return result


STRATEGIES: tuple[StrategyDefinition, ...] = (
    StrategyDefinition("BOS_FVG_RETEST", "BOS + FVG Retest", 1, "Continuation after a structural break and later zone retest.", ("H4", "H1", "M15")),
    StrategyDefinition("CHOCH_REVERSAL", "CHoCH Reversal", 1, "Potential reversal requiring follow-through and a later retest.", ("H4", "H1", "M15")),
    StrategyDefinition("LIQUIDITY_SWEEP_MSS", "Liquidity Sweep + MSS", 1, "Chronological sweep and subsequent market structure shift.", ("H4", "H1", "M15")),
    StrategyDefinition("TREND_CONTINUATION", "Trend Continuation", 1, "Aligned multi-timeframe continuation conditions.", ("H4", "H1", "M15")),
    StrategyDefinition("SUPPORT_RESISTANCE_REJECTION", "Support/Resistance Rejection", 1, "Closed-candle rejection from an existing support or resistance zone.", ("H4", "H1", "M15")),
)
_STRATEGIES = {strategy.code: strategy for strategy in STRATEGIES}


def _timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo else None
    except ValueError:
        return None


def _events(frame: dict[str, Any], kind: str | None = None) -> list[dict[str, Any]]:
    rows = frame.get("events")
    if not isinstance(rows, list):
        return []
    return [row for row in rows if isinstance(row, dict) and (kind is None or row.get("kind") == kind)]


def _make_rule(rule_id: str, name: str, state: RuleState, expected: str, observed: str | None, evidence: tuple[str, ...] = (), required: bool = True, detail: str | None = None) -> RuleEvaluation:
    explanation = detail or {
        RuleState.PASS: "The available analysis satisfies this condition.",
        RuleState.FAIL: "The available analysis contradicts this required condition.",
        RuleState.PENDING: "A later eligible closed-candle observation is required.",
        RuleState.UNKNOWN: "The persisted analysis does not contain enough evidence to decide.",
        RuleState.NOT_APPLICABLE: "This condition is not used by the selected configuration.",
    }[state]
    return RuleEvaluation(rule_id, name, required, state, expected, observed, explanation, evidence)


def _structure_rule(code: str, frame: dict[str, Any] | None, direction: str, name: str = "Structure direction") -> RuleEvaluation:
    if frame is None:
        return _make_rule(code, name, RuleState.UNKNOWN, direction, None)
    value = frame.get("structure")
    if value in {"UNKNOWN", "TRANSITIONING", None}:
        return _make_rule(code, name, RuleState.UNKNOWN, direction, str(value))
    return _make_rule(code, name, RuleState.PASS if value == direction else RuleState.FAIL, direction, str(value))


def _event_rule(code: str, name: str, frame: dict[str, Any] | None, kinds: set[str], direction: str, after: datetime | None = None) -> tuple[RuleEvaluation, list[dict[str, Any]]]:
    if frame is None:
        return _make_rule(code, name, RuleState.UNKNOWN, f"{sorted(kinds)} {direction}", None), []
    found = [event for event in _events(frame) if event.get("kind") in kinds and event.get("direction") == direction]
    dated = [(event, _timestamp(event.get("timestamp"))) for event in found]
    dated = [(event, moment) for event, moment in dated if moment is not None]
    had_valid_timestamp = bool(dated)
    if after is not None:
        dated = [(event, moment) for event, moment in dated if moment is not None and moment > after]
    if dated:
        refs = tuple(str(event.get("id")) for event, _ in dated)
        return _make_rule(code, name, RuleState.PASS, f"{sorted(kinds)} {direction}", str(len(dated)), refs), [event for event, _ in dated]
    all_events = _events(frame)
    if found and not had_valid_timestamp:
        state = RuleState.UNKNOWN
    elif after is not None and had_valid_timestamp:
        state = RuleState.FAIL
    elif any(event.get("kind") in kinds for event in all_events):
        state = RuleState.FAIL
    else:
        state = RuleState.PENDING
    return _make_rule(code, name, state, f"{sorted(kinds)} {direction}", "none after prerequisite" if after else "none"), []


def _pattern_rule(frame: dict[str, Any] | None, direction: str, after: datetime | None) -> RuleEvaluation:
    if frame is None:
        return _make_rule("confirmation.closed_candle", "Confirmation timeframe closed-candle evidence", RuleState.UNKNOWN, direction, None)
    patterns = [event for event in _events(frame, "CANDLE_PATTERN") if event.get("direction") == direction]
    eligible = []
    for event in patterns:
        observed = event.get("evidence", {}).get("pattern", "")
        if direction == "BULLISH" and observed in {"HAMMER", "BULLISH_PIN_BAR", "BULLISH_ENGULFING", "MOMENTUM_CANDLE"}:
            eligible.append(event)
        if direction == "BEARISH" and observed in {"SHOOTING_STAR", "BEARISH_PIN_BAR", "BEARISH_ENGULFING", "MOMENTUM_CANDLE"}:
            eligible.append(event)
    dated = [event for event in eligible if _timestamp(event.get("timestamp")) is not None]
    if after is not None:
        dated = [event for event in dated if _timestamp(event.get("timestamp")) > after]
    if dated:
        return _make_rule("confirmation.closed_candle", "Confirmation timeframe closed-candle evidence", RuleState.PASS, direction, str(len(dated)), tuple(str(item.get("id")) for item in dated))
    state = RuleState.UNKNOWN if any(_timestamp(event.get("timestamp")) is None for event in eligible) else RuleState.PENDING
    return _make_rule("confirmation.closed_candle", "Confirmation timeframe closed-candle evidence", state, direction, "none after prerequisite")


def _evaluate_rules(code: str, result: dict[str, Any], direction: str) -> list[RuleEvaluation]:
    frames = result.get("timeframes") or {}
    h4, h1, m15 = (frames.get(name) for name in ("H4", "H1", "M15"))
    rules: list[RuleEvaluation] = []

    if code == "BOS_FVG_RETEST":
        rules.append(_structure_rule("higher.structure", h4, direction, "H4 structure aligned"))
        bos, bos_events = _event_rule("structure.bos", "Confirmed H1 BOS", h1, {"BOS"}, direction)
        rules.append(bos)
        zones = (h1 or {}).get("zones", [])
        fvgs = [zone for zone in zones if isinstance(zone, dict) and zone.get("kind") == f"FVG_{direction}" and zone.get("status") == "OPEN"]
        rules.append(_make_rule("fvg.active", "Active directional FVG", RuleState.PASS if fvgs else RuleState.PENDING, f"FVG_{direction}", str(len(fvgs)), tuple(str(item.get("id")) for item in fvgs)))
        # Phase 4 stores zones and events separately; it has no explicit BOS-to-FVG
        # association or retest event, so these cannot safely be inferred.
        rules.append(_make_rule("fvg.association", "FVG linked to BOS displacement", RuleState.UNKNOWN, "explicit event-to-zone link", None))
        rules.append(_make_rule("fvg.subsequent_retest", "Subsequent FVG interaction", RuleState.PENDING, "interaction after zone creation", None))
        latest_bos = max((_timestamp(event.get("timestamp")) for event in bos_events), default=None)
        rules.append(_pattern_rule(m15, direction, latest_bos))
    elif code == "CHOCH_REVERSAL":
        opposite = "BEARISH" if direction == "BULLISH" else "BULLISH"
        rules.append(_structure_rule("higher.prior_structure", h4, opposite, "H4 prior opposing structure"))
        choch, chochs = _event_rule("structure.choch", "Confirmed H1 CHoCH", h1, {"CHOCH"}, direction)
        rules.append(choch)
        when = max((_timestamp(event.get("timestamp")) for event in chochs), default=None)
        if when is None:
            follow, follows = _make_rule("structure.follow_through", "H1 structural follow-through", RuleState.PENDING, direction, "waiting for eligible CHoCH"), []
        else:
            follow, follows = _event_rule("structure.follow_through", "H1 structural follow-through", h1, {"BOS", "MSS"}, direction, when)
        rules.append(follow)
        latest = max((_timestamp(event.get("timestamp")) for event in follows), default=when)
        rules.append(_make_rule("pullback.retest", "Post-follow-through pullback/retest", RuleState.PENDING, "explicit later interaction", None))
        rules.append(_pattern_rule(m15, direction, latest))
    elif code == "LIQUIDITY_SWEEP_MSS":
        if h1 is None:
            rules.append(_make_rule("liquidity.sweep", "Pre-existing liquidity sweep", RuleState.UNKNOWN, direction, None))
            rules.append(_make_rule("structure.mss_after_sweep", "MSS after sweep", RuleState.UNKNOWN, direction, None))
            sweep_at = None
        else:
            zones = [zone for zone in h1.get("zones", []) if isinstance(zone, dict) and zone.get("kind") == ("SELL_SIDE_LIQUIDITY" if direction == "BULLISH" else "BUY_SIDE_LIQUIDITY")]
            sweeps = [event for event in _events(h1, "LIQUIDITY_SWEEP") if event.get("direction") == direction]
            valid_sweeps = [
                event for event in sweeps
                if _timestamp(event.get("timestamp")) is not None
                and any(
                    _timestamp(zone.get("created_at")) is not None
                    and _timestamp(zone.get("created_at")) <= _timestamp(event.get("timestamp"))
                    for zone in zones
                )
            ]
            rules.append(_make_rule("liquidity.sweep", "Pre-existing liquidity sweep", RuleState.PASS if valid_sweeps else RuleState.PENDING, direction, str(len(valid_sweeps)), tuple(str(item.get("id")) for item in valid_sweeps)))
            sweep_at = max((_timestamp(item.get("timestamp")) for item in valid_sweeps), default=None)
            if sweep_at is None:
                mss = _make_rule("structure.mss_after_sweep", "MSS after sweep", RuleState.PENDING, direction, "waiting for eligible sweep")
                mss_events = []
            else:
                mss, mss_events = _event_rule("structure.mss_after_sweep", "MSS after sweep", h1, {"MSS"}, direction, sweep_at)
            rules.append(mss)
        rules.append(_make_rule("retracement.valid", "Valid retracement after MSS", RuleState.PENDING, "explicit interaction event", None))
        mss_at = max((_timestamp(event.get("timestamp")) for event in mss_events), default=None)
        rules.append(
            _pattern_rule(m15, direction, mss_at)
            if mss_at is not None
            else _make_rule("confirmation.closed_candle", "Confirmation timeframe closed-candle evidence", RuleState.PENDING, direction, "waiting for later MSS")
        )
    elif code == "TREND_CONTINUATION":
        rules.append(_structure_rule("higher.structure", h4, direction, "H4 trend direction"))
        rules.append(_structure_rule("structure.direction", h1, direction, "H1 structure direction"))
        local, events = _event_rule("confirmation.local_structure", "M15 continuation structure event", m15, {"BOS", "MSS"}, direction)
        rules.append(local)
        rules.append(_pattern_rule(m15, direction, max((_timestamp(event.get("timestamp")) for event in events), default=None)))
    elif code == "SUPPORT_RESISTANCE_REJECTION":
        rules.append(_structure_rule("higher.context", h4, direction, "H4 context"))
        expected_zone = "SUPPORT" if direction == "BULLISH" else "RESISTANCE"
        zones = (h1 or {}).get("zones", [])
        found = [zone for zone in zones if isinstance(zone, dict) and zone.get("kind") == expected_zone and zone.get("status") not in {"INVALIDATED", "BROKEN", "EXPIRED"} and _timestamp(zone.get("created_at")) is not None]
        rules.append(_make_rule("zone.active", "Active support/resistance zone", RuleState.PASS if found else (RuleState.UNKNOWN if h1 is None else RuleState.PENDING), expected_zone, str(len(found)), tuple(str(item.get("id")) for item in found)))
        # Patterns are confirmed on closed candles by Phase 4 but are not linked to a zone.
        rules.append(_make_rule("zone.interaction", "Zone interaction and rejection", RuleState.UNKNOWN, "closed-candle interaction linked to zone", None))
        rules.append(_pattern_rule(m15, direction, None))
    return rules


def evaluate_strategy(code: str, result: dict[str, Any], *, analysis_id: str | None = None) -> StrategyEvaluation:
    """Evaluate a strategy from one immutable analysis result."""
    strategy = _STRATEGIES.get(code)
    if strategy is None:
        raise ValueError(f"unknown strategy code: {code}")
    timestamp = result.get("analysis_timestamp")
    cutoff = _timestamp(timestamp)
    source = result.get("source", "unavailable")
    frames = result.get("timeframes") if isinstance(result.get("timeframes"), dict) else {}
    gate_ok = (
        source == "mt5"
        and cutoff is not None
        and result.get("analysis_status") == "COMPLETED"
        and result.get("data_quality") == "VALID"
        and result.get("market_data_freshness") == "FRESH"
        and result.get("market_analysis_freshness") == "FRESH"
        and all(
            isinstance(frames.get(tf), dict)
            and frames[tf].get("analysis_status") == "COMPLETED"
            and frames[tf].get("data_quality") == "VALID"
            for tf in strategy.timeframes
        )
    )
    if not gate_ok:
        rules = (_make_rule("readiness.verified_mt5", "Verified complete MT5 analysis and fresh market data", RuleState.UNKNOWN, "complete valid MT5 H4/H1/M15 analysis and fresh quote and analysis", f"source={source}; quote={result.get('market_data_freshness', 'UNKNOWN')}; analysis={result.get('market_analysis_freshness', 'UNKNOWN')}", detail="Candidate generation is blocked until complete, valid MT5 analysis, a fresh symbol quote and a recent analysis run are available."),)
        return StrategyEvaluation(str(result.get("symbol", "")), str(source), analysis_id or result.get("analysis_id"), timestamp, strategy, "NEUTRAL", SetupStatus.BLOCKED, Decision.UNAVAILABLE, rules, str(result.get("alignment", "INSUFFICIENT_DATA")))

    # Defensively exclude any event/zone later than the immutable run cutoff.
    # The Phase 4 producer already does this for candles; this guards persisted
    # or manually supplied results against accidental look-ahead.
    safe_result = dict(result)
    safe_frames = {}
    for timeframe, frame in frames.items():
        if not isinstance(frame, dict):
            continue
        safe_frame = dict(frame)
        safe_frame["events"] = [
            event for event in _events(frame)
            if _timestamp(event.get("timestamp")) is None or _timestamp(event.get("timestamp")) <= cutoff
        ]
        zones = frame.get("zones", [])
        safe_frame["zones"] = [
            zone for zone in zones
            if isinstance(zone, dict)
            and _timestamp(zone.get("created_at")) is not None
            and _timestamp(zone.get("created_at")) <= cutoff
        ] if isinstance(zones, list) else []
        safe_frames[timeframe] = safe_frame
    safe_result["timeframes"] = safe_frames

    directions = ("BULLISH", "BEARISH")
    evaluated = [(direction, _evaluate_rules(code, safe_result, direction)) for direction in directions]
    confirmed = [(direction, rules) for direction, rules in evaluated if all(rule.state == RuleState.PASS for rule in rules if rule.required)]
    if len(confirmed) == 1:
        direction, selected = confirmed[0]
        decision = Decision.BUY_CANDIDATE if direction == "BULLISH" else Decision.SELL_CANDIDATE
        status = SetupStatus.TECHNICALLY_CONFIRMED
    else:
        # Prefer WAIT whenever evidence is incomplete or contradictory; only use
        # NO_SETUP when both directional evaluations contain a hard required failure.
        all_rules = [rule for _, rules in evaluated for rule in rules]
        if confirmed or len(confirmed) > 1:
            direction, selected = "NEUTRAL", all_rules
        elif any(rule.state in {RuleState.PENDING, RuleState.UNKNOWN} for rule in all_rules if rule.required):
            direction, selected, decision, status = "NEUTRAL", all_rules, Decision.WAIT, SetupStatus.MONITORING
        else:
            direction, selected, decision, status = "NEUTRAL", all_rules, Decision.NO_SETUP, SetupStatus.DETECTED
    return StrategyEvaluation(str(result.get("symbol", "")), str(source), analysis_id or result.get("analysis_id"), timestamp, strategy, direction, status, decision, tuple(selected), str(result.get("alignment", "INSUFFICIENT_DATA")))


def list_strategies() -> list[dict[str, Any]]:
    """Return registered strategies; BOS/FVG is the sole initial enabled default."""
    return [
        {**asdict(item), "timeframes": list(item.timeframes), "enabled_by_default": item.code == "BOS_FVG_RETEST"}
        for item in STRATEGIES
    ]
