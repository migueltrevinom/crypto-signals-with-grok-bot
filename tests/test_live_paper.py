"""Live paper helpers: risk setting and the JSON item shape."""

from datetime import UTC, datetime, timedelta

from scripts.live_paper import signal_item, trade_item

from Repositories.MarketData.modules.candles import CandleBar
from Repositories.PaperTrading.modules.simulator import EntrySignal, simulate


def _setup() -> tuple[EntrySignal, dict]:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    bars = [
        CandleBar(
            exchange="binance", symbol="BTCUSDT", timeframe="4h",
            open_time=start + timedelta(hours=4 * i),
            open=100, high=101, low=99, close=100, volume=1,
        )
        for i in range(3)
    ]
    entry = EntrySignal(
        "binance", "BTCUSDT", "4h", "long", bars[0].close_time, 100, 95, 4, 90,
        9, "sig1", 99, 101, "test", {"trigger": "mode_confirmed"},
    )
    return entry, {"4h": bars}


def test_risk_fraction_scales_size() -> None:
    entry, bars = _setup()
    one = simulate([entry], bars, slippage_bps=0, exit_mode="opposite", risk_fraction=0.01)
    two = simulate([entry], bars, slippage_bps=0, exit_mode="opposite", risk_fraction=0.02)
    assert one.trades[0].size == 10.0
    assert two.trades[0].size == 20.0


def test_items_carry_alert_fields() -> None:
    entry, bars = _setup()
    trade = simulate([entry], bars, slippage_bps=0, exit_mode="opposite").trades[0]
    for item in (signal_item(entry, trade), trade_item(trade, entry)):
        for key in (
            "exchange", "symbol", "timeframe", "direction", "signal_type",
            "price", "stop", "size", "R", "candle_close_time",
        ):
            assert key in item
        assert item["signal_type"] == "mode_confirmed"
        assert item["candle_close_time"].endswith("Z")
    assert trade_item(trade, entry)["status"] == "open"
