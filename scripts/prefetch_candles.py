"""Fill reports/.cache. No orders."""

import asyncio
from datetime import UTC, datetime

from scripts.history import get_series

EXCHANGES = ("binance", "kucoin")
SYMBOLS = (
    "BTCUSDT",
    "ETHUSDT",
    "SOLUSDT",
    "ARBUSDT",
    "BNBUSDT",
    "XRPUSDT",
    "ADAUSDT",
    "DOGEUSDT",
    "AVAXUSDT",
    "LINKUSDT",
)
START = datetime(2017, 1, 1, tzinfo=UTC)


async def main() -> None:
    for exchange in EXCHANGES:
        for symbol in SYMBOLS:
            print(f"[fetch] {exchange} {symbol}", flush=True)
            series = await get_series(exchange, symbol, START)
            counts = {timeframe: len(bars) for timeframe, bars in series.items()}
            print(f"[ok] {exchange} {symbol} {counts}", flush=True)
    print("[prefetch done]", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
