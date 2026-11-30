"""Live paper trading pass. No live orders and no exchange API keys.

Each run:
1. Loads closed candles for every monitored pair (Binance and KuCoin public klines).
2. Builds time@mode entries from candles that closed after the house paper
   account's forward start (set on the first run, so this is a forward record).
3. Appends new entries to the hash-chained `signal_logs`.
4. Replays the paper simulator on those entries (default exit: `opposite`) and
   stores each paper trade in `live_paper_trades`, so opens and closes are
   reported once.
5. Prints one JSON summary:
   {new_signals, opened, closed, open_positions, equity, ...}

The replay is causal and deterministic, so running it again on the same
candles reports nothing new.

Settings (env): LIVE_PAPER_EXIT_MODE (opposite), LIVE_PAPER_RISK_FRACTION (0.01),
LIVE_PAPER_EQUITY (10000), LIVE_PAPER_LOOKBACK_DAYS (800).
"""

import argparse
import asyncio
import json
import os
from datetime import UTC, datetime, timedelta
from typing import Any

from app.documents import DOCUMENT_MODELS
from Core.database import connect, disconnect, get_database
from Repositories.MarketData.modules.market_module import load_candles
from Repositories.Pairs.modules.pair_module import monitored_pairs
from Repositories.PaperTrading.models.paper_account_model import PaperAccount
from Repositories.PaperTrading.models.paper_fill_model import PaperFill
from Repositories.PaperTrading.modules.simulator import (
    EXIT_MODES,
    EntrySignal,
    PaperTrade,
    simulate,
)
from Repositories.Performance.models.signal_log_model import SignalLog
from Repositories.Performance.modules.hashchain import GENESIS, chain_hash
from Repositories.Signals.modules.engine_module import LADDER, prepare

DEFAULT_PAIRS = [
    (exchange, symbol)
    for exchange in ("binance", "kucoin")
    for symbol in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "ARBUSDT")
]
TRADES = "live_paper_trades"


def _iso(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _settings() -> dict[str, Any]:
    exit_mode = os.environ.get("LIVE_PAPER_EXIT_MODE", "opposite")
    if exit_mode not in EXIT_MODES:
        raise SystemExit(f"unknown LIVE_PAPER_EXIT_MODE {exit_mode}")
    return {
        "exit_mode": exit_mode,
        "risk_fraction": float(os.environ.get("LIVE_PAPER_RISK_FRACTION", "0.01")),
        "equity": float(os.environ.get("LIVE_PAPER_EQUITY", "10000")),
        "lookback_days": int(os.environ.get("LIVE_PAPER_LOOKBACK_DAYS", "800")),
    }


def signal_item(entry: EntrySignal, trade: PaperTrade | None) -> dict[str, Any]:
    return {
        "signal_id": entry.signal_id,
        "exchange": entry.exchange,
        "symbol": entry.symbol,
        "timeframe": entry.timeframe,
        "direction": entry.direction,
        "signal_type": entry.inputs.get("trigger", "entry_plan"),
        "price": entry.price,
        "stop": entry.stop,
        "size": trade.size if trade else None,
        "R": round(trade.r_multiple, 4) if trade else None,
        "score": entry.score,
        "paper_action": "opened" if trade else "blocked",
        "candle_close_time": _iso(entry.close_time),
    }


def trade_item(trade: PaperTrade, entry: EntrySignal | None) -> dict[str, Any]:
    return {
        "signal_id": trade.signal_id,
        "exchange": trade.exchange,
        "symbol": trade.symbol,
        "timeframe": trade.timeframe,
        "direction": trade.direction,
        "signal_type": entry.inputs.get("trigger", "entry_plan") if entry else None,
        "price": trade.entry,
        "stop": trade.stop,
        "size": trade.size,
        "R": round(trade.r_multiple, 4),
        "pnl": round(trade.pnl, 4),
        "exit": trade.exit,
        "exit_reason": trade.exit_reason,
        "candle_close_time": _iso(trade.opened_at),
        "closed_at": _iso(trade.closed_at),
        "status": "closed" if trade.realized else "open",
    }


async def _append_signal_log(entry: EntrySignal) -> SignalLog:
    last = await SignalLog.find_all().sort("-seq").limit(1).to_list()
    prev_hash = last[0].chain_hash if last else GENESIS
    seq = (last[0].seq + 1) if last else 1
    payload = {
        "signal_id": entry.signal_id,
        "exchange": entry.exchange,
        "symbol": entry.symbol,
        "timeframe": entry.timeframe,
        "direction": entry.direction,
        "close_time": _iso(entry.close_time),
        "price": entry.price,
        "stop": entry.stop,
        "level": entry.level,
        "atr": entry.atr,
        "score": entry.score,
        "inputs": entry.inputs,
    }
    row = SignalLog(
        seq=seq,
        signal_id=entry.signal_id,
        candle_close_time=entry.close_time,
        strategy_version=entry.strategy_version,
        payload=payload,
        prev_hash=prev_hash,
        chain_hash=chain_hash(prev_hash, payload),
    )
    await row.insert()
    return row


async def _house_account(now: datetime) -> PaperAccount:
    account = await PaperAccount.find_one(PaperAccount.kind == "house")
    if account is None:
        account = PaperAccount(kind="house", forward_started_at=now, fee_bps=10, slippage_bps=5)
        await account.insert()
    if account.forward_started_at is None:
        account.forward_started_at = now
        await account.save()
    return account


async def run_once(now: datetime | None = None) -> dict[str, Any]:
    settings = _settings()
    now = now or datetime.now(UTC)
    account = await _house_account(now)
    forward_start = account.forward_started_at
    if forward_start.tzinfo is None:
        forward_start = forward_start.replace(tzinfo=UTC)
    trades_coll = get_database()[TRADES]
    await trades_coll.create_index(
        [("account_id", 1), ("signal_id", 1)], unique=True, name="account_signal"
    )
    pairs = [(pair.exchange, pair.symbol) for pair in await monitored_pairs()] or DEFAULT_PAIRS
    start = now - timedelta(days=settings["lookback_days"])
    summary: dict[str, Any] = {
        "new_signals": [],
        "opened": [],
        "closed": [],
        "open_positions": [],
        "errors": [],
    }
    realized = 0.0
    unrealized = 0.0
    for exchange, symbol in sorted(pairs):
        try:
            series = {tf: await load_candles(exchange, symbol, tf, start, now=now) for tf in LADDER}
        except Exception as exc:  # noqa: BLE001 - one bad venue must not stop the pass
            summary["errors"].append(f"{exchange} {symbol}: {type(exc).__name__}: {exc}")
            continue
        entries, _ = prepare(
            exchange, symbol, series, window_start=forward_start, with_trails=False
        )
        sim = simulate(
            entries,
            series,
            equity=settings["equity"],
            exit_mode=settings["exit_mode"],
            risk_fraction=settings["risk_fraction"],
        )
        by_signal = {entry.signal_id: entry for entry in entries}
        trade_by_signal = {trade.signal_id: trade for trade in sim.trades}
        for entry in entries:
            if await SignalLog.find_one(SignalLog.signal_id == entry.signal_id):
                continue
            await _append_signal_log(entry)
            summary["new_signals"].append(signal_item(entry, trade_by_signal.get(entry.signal_id)))
        for trade in sim.trades:
            entry = by_signal.get(trade.signal_id)
            item = trade_item(trade, entry)
            key = {"account_id": account.id, "signal_id": trade.signal_id}
            existing = await trades_coll.find_one(key)
            if existing is None:
                summary["opened"].append(item)
                log = await SignalLog.find_one(SignalLog.signal_id == trade.signal_id)
                if log is not None and not await PaperFill.find_one(
                    PaperFill.account_id == account.id, PaperFill.signal_log_id == log.id
                ):
                    await PaperFill(
                        account_id=account.id,
                        signal_log_id=log.id,
                        side=trade.direction,
                        fill_price=trade.entry,
                        fee_quote=trade.entry_fee,
                        slippage_bps=account.slippage_bps,
                        opened_at=trade.opened_at,
                    ).insert()
            if trade.realized and (existing is None or existing.get("status") != "closed"):
                summary["closed"].append(item)
                log = await SignalLog.find_one(SignalLog.signal_id == trade.signal_id)
                if log is not None:
                    fill = await PaperFill.find_one(
                        PaperFill.account_id == account.id, PaperFill.signal_log_id == log.id
                    )
                    if fill is not None:
                        fill.closed_at = trade.closed_at
                        fill.r_multiple = trade.r_multiple
                        await fill.save()
            await trades_coll.update_one(
                key, {"$set": {**item, "updated_at": now}}, upsert=True
            )
            if trade.realized:
                realized += trade.pnl
            else:
                unrealized += trade.pnl
                summary["open_positions"].append(item)
    summary["equity"] = round(settings["equity"] + realized + unrealized, 2)
    summary["realized_pnl"] = round(realized, 2)
    summary["unrealized_pnl"] = round(unrealized, 2)
    summary["settings"] = {**settings, "pairs": len(pairs)}
    summary["forward_started_at"] = _iso(forward_start)
    summary["ran_at"] = _iso(now)
    if not summary["errors"]:
        del summary["errors"]
    return summary


async def _main_async() -> dict[str, Any]:
    await connect(DOCUMENT_MODELS)
    try:
        return await run_once()
    finally:
        await disconnect()


def main() -> None:
    parser = argparse.ArgumentParser(description="One live paper trading pass. No live orders.")
    parser.parse_args()
    print(json.dumps(asyncio.run(_main_async()), default=str))


if __name__ == "__main__":
    main()
