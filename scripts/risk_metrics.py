"""Path statistics and trade-order Monte Carlo. No parameter search."""

import math
from datetime import datetime

import numpy as np

from scripts.stats import window_bounds

RUIN_FRACTION = 0.50
DD_LEVELS = (0.30, 0.50)


def _returns(curve: list[tuple[datetime, float]]) -> list[float]:
    out = []
    for previous, current in zip(curve, curve[1:]):
        if previous[1] > 0:
            out.append(current[1] / previous[1] - 1)
    return out


def path_stats(curve: list[tuple[datetime, float]]) -> dict:
    if len(curve) < 3:
        return {
            "return": None,
            "cagr": None,
            "sharpe": None,
            "sortino": None,
            "max_dd": None,
            "dd_days": None,
            "dd_open": None,
            "worst_month": None,
        }
    returns = _returns(curve)
    mean = sum(returns) / len(returns) if returns else 0.0
    var = sum((item - mean) ** 2 for item in returns) / max(len(returns) - 1, 1)
    std = math.sqrt(var)
    downside = [min(item, 0.0) for item in returns]
    down_std = math.sqrt(sum(item**2 for item in downside) / max(len(returns) - 1, 1))
    days = max((curve[-1][0] - curve[0][0]).days, 1)
    total = None
    cagr = None
    if curve[0][1] > 0 and curve[-1][1] > 0:
        total = curve[-1][1] / curve[0][1] - 1
        cagr = (curve[-1][1] / curve[0][1]) ** (365 / days) - 1
    peak = curve[0][1]
    peak_at = curve[0][0]
    underwater_at: datetime | None = None
    longest = 0
    max_dd = 0.0
    recovered = True
    for moment, value in curve:
        if value >= peak and peak > 0:
            if underwater_at is not None:
                longest = max(longest, (moment - underwater_at).days)
            peak = value
            peak_at = moment
            underwater_at = None
        elif peak > 0:
            max_dd = max(max_dd, (peak - value) / peak)
            if underwater_at is None:
                underwater_at = peak_at
            longest = max(longest, (moment - underwater_at).days)
            recovered = False
        else:
            max_dd = 1.0
            recovered = False
    months: dict[tuple[int, int], list[float]] = {}
    for previous, current in zip(curve, curve[1:]):
        if previous[1] <= 0:
            continue
        key = (current[0].year, current[0].month)
        months.setdefault(key, [previous[1], previous[1]])
        months[key][1] = current[1]
    worst = None
    for start_eq, end_eq in months.values():
        if start_eq <= 0:
            continue
        change = end_eq / start_eq - 1
        if worst is None or change < worst:
            worst = change
    sharpe = mean / std * math.sqrt(365) if std > 0 else None
    sortino = mean / down_std * math.sqrt(365) if down_std > 0 else None
    return {
        "return": total,
        "cagr": cagr,
        "sharpe": sharpe,
        "sortino": sortino,
        "max_dd": max_dd,
        "dd_days": longest,
        "dd_open": underwater_at is not None and not recovered,
        "worst_month": worst,
    }


def buy_hold_curve(
    dailies: dict[tuple[str, str], list], start: str, end: str
) -> list[tuple[datetime, float]]:
    begin, finish = window_bounds(start, end)
    grouped: dict[datetime, list[float]] = {}
    for bars in dailies.values():
        window = [bar for bar in bars if begin <= bar.close_time <= finish]
        for previous, current in zip(window, window[1:]):
            if previous.close > 0:
                change = current.close / previous.close - 1
                grouped.setdefault(current.close_time, []).append(change)
    equity = 1.0
    curve = []
    for day in sorted(grouped):
        rets = grouped[day]
        equity *= 1 + sum(rets) / len(rets)
        curve.append((day, equity))
    return curve


def portfolio_curve(
    trades: list,
    dailies: dict[tuple[str, str], list],
    start: str,
    end: str,
    start_equity: float,
) -> list[tuple[datetime, float]]:
    begin, finish = window_bounds(start, end)
    days = sorted(
        {
            bar.close_time
            for bars in dailies.values()
            for bar in bars
            if begin <= bar.close_time <= finish
        }
    )
    indexes = {key: [bar.close_time for bar in bars] for key, bars in dailies.items()}
    curve = []
    for day in days:
        realized = sum(
            trade.pnl
            for trade in trades
            if trade.realized and trade.closed_at is not None and trade.closed_at <= day
        )
        unrealized = 0.0
        for trade in trades:
            if trade.opened_at > day:
                continue
            if trade.closed_at is not None and trade.closed_at <= day:
                continue
            price = _close_on(dailies, indexes, (trade.exchange, trade.symbol), day)
            if price is None:
                price = trade.entry
            sign = 1 if trade.direction == "long" else -1
            unrealized += trade.size * (price - trade.entry) * sign - trade.entry_fee
        curve.append((day, start_equity + realized + unrealized))
    return curve


def _close_on(dailies, indexes, key, when: datetime) -> float | None:
    bars = dailies.get(key, [])
    times = indexes.get(key, [])
    lo, hi = 0, len(times)
    while lo < hi:
        mid = (lo + hi) // 2
        if times[mid] <= when:
            lo = mid + 1
        else:
            hi = mid
    if lo == 0:
        return None
    return bars[lo - 1].close


def reshuffle_risk(
    r_multiples: list[float],
    risk_fraction: float,
    *,
    runs: int = 1000,
    seed: int = 7,
) -> dict:
    """Permute closed-trade R and bet `risk_fraction` of equity on each, in sequence.

    This is not the overlapping historical path. It answers how often a reordering
    of the same bets reaches a 30% drawdown, a 50% drawdown, or half the starting equity.
    """
    if not r_multiples:
        return {"p30": None, "p50": None, "p_ruin": None, "runs": 0}
    values = np.asarray(r_multiples, dtype=float)
    rng = np.random.default_rng(seed)
    hit30 = hit50 = ruin = 0
    for _ in range(runs):
        order = rng.permutation(values)
        equity = 1.0
        peak = 1.0
        max_dd = 0.0
        ruined = False
        for multiple in order:
            equity *= 1 + risk_fraction * float(multiple)
            if equity <= RUIN_FRACTION:
                ruined = True
            if equity <= 0:
                max_dd = 1.0
                ruined = True
                break
            peak = max(peak, equity)
            max_dd = max(max_dd, (peak - equity) / peak)
        if max_dd >= DD_LEVELS[0]:
            hit30 += 1
        if max_dd >= DD_LEVELS[1]:
            hit50 += 1
        if ruined:
            ruin += 1
    return {
        "p30": hit30 / runs,
        "p50": hit50 / runs,
        "p_ruin": ruin / runs,
        "runs": runs,
    }
