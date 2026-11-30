"""Shared-equity paper book. No live orders.

One cash balance for every pair. One open trade per pair. The published
opposite exit is the only exit: a stop, or an opposite signal that closes
and may reverse. New trades are sized off realized cash. Gross notional
stays within equity times leverage (1 means spot, no extra leverage).
Open risk is the cash that the stops can still lose, and a new trade is
refused when that sum would exceed the portfolio cap.
"""

from dataclasses import dataclass, field
from datetime import datetime

from Repositories.MarketData.modules.candles import CandleBar
from Repositories.PaperTrading.modules.simulator import (
    DEFAULT_EQUITY,
    DEFAULT_SLIPPAGE_BPS,
    TAKER_FEE,
    EntrySignal,
    PaperTrade,
    _fill,
)

TOTAL_RISK_CAP = 0.10
DEFAULT_LEVERAGE = 1.0


@dataclass
class PairBook:
    exchange: str
    symbol: str
    entries: list[EntrySignal]
    bars: dict[str, list[CandleBar]]


@dataclass
class Expectancy:
    mean_r: float
    mean_days: float
    n: int


@dataclass
class PortfolioResult:
    trades: list[PaperTrade] = field(default_factory=list)
    blocked: int = 0
    cap_skipped: int = 0
    negative_skipped: int = 0
    equity: float = DEFAULT_EQUITY


class _Pos:
    def __init__(
        self, entry: EntrySignal, fill: float, size: float, risk: float, fee: float
    ) -> None:
        self.entry = entry
        self.fill = fill
        self.size = size
        self.risk = risk
        self.entry_fee = fee
        self.stop = entry.stop
        self.direction = entry.direction
        self.notional = fill * size
        self.next_index = 0


def _index_after(bars: list[CandleBar], when: datetime) -> int:
    lo, hi = 0, len(bars)
    while lo < hi:
        mid = (lo + hi) // 2
        if bars[mid].close_time <= when:
            lo = mid + 1
        else:
            hi = mid
    return lo


def _price_at(bars: list[CandleBar], when: datetime) -> float | None:
    lo, hi = 0, len(bars)
    while lo < hi:
        mid = (lo + hi) // 2
        if bars[mid].close_time <= when:
            lo = mid + 1
        else:
            hi = mid
    if lo == 0:
        return None
    return bars[lo - 1].close


def build_expectancy(trades: list[PaperTrade], as_of: datetime, min_n: int = 8) -> dict:
    """In-sample closed trades only. Buckets below min_n fall back to the pair, then all."""
    groups: dict[tuple, list[PaperTrade]] = {}
    usable = [
        trade
        for trade in trades
        if trade.realized and trade.closed_at is not None and trade.closed_at <= as_of
    ]
    for trade in usable:
        key = (trade.exchange, trade.symbol, trade.timeframe)
        groups.setdefault(key, []).append(trade)
        groups.setdefault((trade.exchange, trade.symbol, "*"), []).append(trade)
    groups[("*", "*", "*")] = usable

    def _pack(rows: list[PaperTrade]) -> Expectancy:
        days = [
            (row.closed_at - row.opened_at).total_seconds() / 86400
            for row in rows
            if row.closed_at is not None
        ]
        mean_r = sum(row.r_multiple for row in rows) / len(rows)
        mean_days = sum(days) / len(days) if days else 1.0
        return Expectancy(mean_r, mean_days, len(rows))

    packed = {key: _pack(rows) for key, rows in groups.items() if rows}
    packed["_min_n"] = min_n  # type: ignore[assignment]
    return packed


def lookup_expectancy(table: dict, entry: EntrySignal) -> Expectancy | None:
    min_n = table.get("_min_n", 8)
    for key in (
        (entry.exchange, entry.symbol, entry.timeframe),
        (entry.exchange, entry.symbol, "*"),
        ("*", "*", "*"),
    ):
        stats = table.get(key)
        if isinstance(stats, Expectancy) and stats.n >= min_n:
            return stats
    stats = table.get(("*", "*", "*"))
    return stats if isinstance(stats, Expectancy) else None


def turnover_score(entry: EntrySignal, table: dict) -> float | None:
    """Expected R per unit of notional per day. None skips a non-positive edge."""
    stats = lookup_expectancy(table, entry)
    if stats is None or stats.mean_r <= 0:
        return None
    distance = abs(entry.price - entry.stop)
    if distance <= 0 or entry.price <= 0:
        return None
    capital = entry.price / distance
    days = max(stats.mean_days, 0.25)
    return stats.mean_r / (capital * days)


def simulate_portfolio(
    books: list[PairBook],
    *,
    equity: float = DEFAULT_EQUITY,
    risk_fraction: float = 0.01,
    total_risk_cap: float = TOTAL_RISK_CAP,
    allocation: str = "fcfs",
    expectancy: dict | None = None,
    slippage_bps: float = DEFAULT_SLIPPAGE_BPS,
    leverage: float = DEFAULT_LEVERAGE,
) -> PortfolioResult:
    """`fcfs` takes a tied timestamp in symbol order. `turnover` funds the highest score first."""
    if allocation not in {"fcfs", "turnover"}:
        raise ValueError(allocation)
    table = expectancy or {}
    grouped: dict[datetime, list[EntrySignal]] = {}
    bars_of: dict[tuple[str, str, str], list[CandleBar]] = {}
    daily: dict[tuple[str, str], list[CandleBar]] = {}
    for book in books:
        key = (book.exchange, book.symbol)
        daily[key] = book.bars.get("1d", [])
        for entry in book.entries:
            grouped.setdefault(entry.close_time, []).append(entry)
            bar_key = (book.exchange, book.symbol, entry.timeframe)
            bars_of[bar_key] = book.bars.get(entry.timeframe, [])
    if leverage <= 0:
        raise ValueError(leverage)
    cash = equity
    deployed = 0.0
    open_book: dict[tuple[str, str], _Pos] = {}
    closed: list[PaperTrade] = []
    blocked = 0
    cap_skipped = 0
    negative_skipped = 0

    def _close(pos: _Pos, price: float, when: datetime, reason: str) -> None:
        nonlocal cash, deployed
        exit_fill = _fill(price, pos.direction, slippage_bps, entering=False)
        fee_rate = TAKER_FEE.get(pos.entry.exchange, 0.001)
        exit_fee = exit_fill * pos.size * fee_rate
        sign = 1 if pos.direction == "long" else -1
        pnl = pos.size * (exit_fill - pos.fill) * sign - pos.entry_fee - exit_fee
        cash += pnl
        deployed -= pos.notional
        closed.append(
            PaperTrade(
                signal_id=pos.entry.signal_id,
                exchange=pos.entry.exchange,
                symbol=pos.entry.symbol,
                timeframe=pos.entry.timeframe,
                direction=pos.direction,
                opened_at=pos.entry.close_time,
                closed_at=when,
                entry=pos.fill,
                stop=pos.stop,
                exit=exit_fill,
                exit_reason=reason,
                size=pos.size,
                pnl=pnl,
                r_multiple=(pnl / pos.risk) if pos.risk else 0.0,
                fee=pos.entry_fee + exit_fee,
                realized=True,
                entry_fee=pos.entry_fee,
                variant=allocation,
            )
        )

    def _advance(until: datetime) -> None:
        for key, pos in list(open_book.items()):
            bars = bars_of.get((pos.entry.exchange, pos.entry.symbol, pos.entry.timeframe), [])
            index = pos.next_index
            while index < len(bars):
                bar = bars[index]
                if bar.close_time <= pos.entry.close_time:
                    index += 1
                    continue
                if bar.close_time > until:
                    break
                if pos.direction == "long" and bar.low <= pos.stop:
                    # A bar that opens through the stop fills at the open. Otherwise at the stop.
                    raw = bar.open if bar.open < pos.stop else pos.stop
                    _close(pos, raw, bar.close_time, "stop")
                    open_book.pop(key, None)
                    break
                if pos.direction == "short" and bar.high >= pos.stop:
                    raw = bar.open if bar.open > pos.stop else pos.stop
                    _close(pos, raw, bar.close_time, "stop")
                    open_book.pop(key, None)
                    break
                index += 1
            if key in open_book:
                open_book[key].next_index = index

    def _try_open(entry: EntrySignal, now: datetime) -> None:
        nonlocal cap_skipped, deployed
        if cash <= 0:
            cap_skipped += 1
            return
        room = cash * leverage - deployed
        open_risk = sum(pos.risk for pos in open_book.values())
        full_risk = cash * risk_fraction
        # A new trade takes a full risk unit or it is not opened. The notional
        # cap can still make the dollars at risk smaller when the stop is tight.
        if room <= 1e-9 or open_risk + full_risk > cash * total_risk_cap + 1e-4:
            cap_skipped += 1
            return
        fill = _fill(entry.price, entry.direction, slippage_bps, entering=True)
        distance = abs(fill - entry.stop)
        if distance <= 0 or fill <= 0:
            cap_skipped += 1
            return
        size = min(full_risk / distance, room / fill)
        if size <= 0:
            cap_skipped += 1
            return
        notional = fill * size
        risk = size * distance
        if deployed + notional > cash * leverage + 1e-6:
            raise RuntimeError("notional cap breached")
        if open_risk + risk > cash * total_risk_cap + 1e-4:
            raise RuntimeError("open risk cap breached")
        fee_rate = TAKER_FEE.get(entry.exchange, 0.001)
        pos = _Pos(entry, fill, size, risk, fill * size * fee_rate)
        bars = bars_of.get((entry.exchange, entry.symbol, entry.timeframe), [])
        pos.next_index = _index_after(bars, entry.close_time)
        open_book[(entry.exchange, entry.symbol)] = pos
        deployed += pos.notional

    for when in sorted(grouped):
        _advance(when)
        batch = grouped[when]
        ranked: list[tuple[float, EntrySignal]] = []
        for entry in batch:
            key = (entry.exchange, entry.symbol)
            pos = open_book.get(key)
            if pos is not None and pos.direction == entry.direction:
                blocked += 1
                continue
            if pos is not None and pos.direction != entry.direction:
                _close(pos, entry.price, when, "opposite_signal")
                open_book.pop(key, None)
            if allocation == "turnover":
                score = turnover_score(entry, table)
                if score is None:
                    negative_skipped += 1
                    continue
                ranked.append((score, entry))
            else:
                ranked.append((0.0, entry))
        if allocation == "turnover":
            ranked.sort(key=lambda item: (-item[0], item[1].exchange, item[1].symbol))
        else:
            ranked.sort(key=lambda item: (item[1].exchange, item[1].symbol, item[1].timeframe))
        for _score, entry in ranked:
            if (entry.exchange, entry.symbol) in open_book:
                blocked += 1
                continue
            _try_open(entry, when)

    horizons = [item for item in grouped]
    horizons.extend(bars[-1].close_time for bars in bars_of.values() if bars)
    horizons.extend(bars[-1].close_time for bars in daily.values() if bars)
    if horizons:
        _advance(max(horizons))
    last_time = max(horizons) if horizons else None
    still_open: list[PaperTrade] = []
    for pos in open_book.values():
        price = None
        if last_time is not None:
            price = _price_at(daily[(pos.entry.exchange, pos.entry.symbol)], last_time)
        mark = price if price is not None else pos.fill
        sign = 1 if pos.direction == "long" else -1
        pnl = pos.size * (mark - pos.fill) * sign - pos.entry_fee
        still_open.append(
            PaperTrade(
                signal_id=pos.entry.signal_id,
                exchange=pos.entry.exchange,
                symbol=pos.entry.symbol,
                timeframe=pos.entry.timeframe,
                direction=pos.direction,
                opened_at=pos.entry.close_time,
                closed_at=None,
                entry=pos.fill,
                stop=pos.stop,
                exit=mark,
                exit_reason="open",
                size=pos.size,
                pnl=pnl,
                r_multiple=(pnl / pos.risk) if pos.risk else 0.0,
                fee=pos.entry_fee,
                realized=False,
                entry_fee=pos.entry_fee,
                variant=allocation,
            )
        )
    closed_pnl = sum(trade.pnl for trade in closed)
    if abs(cash - (equity + closed_pnl)) > 1e-4:
        raise RuntimeError("closed PnL does not reconcile to cash")
    return PortfolioResult(
        trades=closed + still_open,
        blocked=blocked,
        cap_skipped=cap_skipped,
        negative_skipped=negative_skipped,
        equity=cash,
    )
