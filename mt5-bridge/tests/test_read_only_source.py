from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_expert_advisor_is_read_only():
    source = "\n".join(path.read_text() for path in [ROOT / "Experts/SmartTradeBridge.mq5", *sorted((ROOT / "Include/SmartTrade").glob("*.mqh"))])
    forbidden = ("OrderSend(", "OrderSendAsync(", "CTrade", ".Buy(", ".Sell(", ".PositionClose(", ".OrderDelete(")
    assert all(token not in source for token in forbidden)
    assert "void OnTick()" in source
    assert "WebRequest" not in (ROOT / "Experts/SmartTradeBridge.mq5").read_text()
