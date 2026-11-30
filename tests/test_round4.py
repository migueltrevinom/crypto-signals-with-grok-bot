"""Shared-equity caps, turnover ranking, and purged walk-forward splits."""

from datetime import UTC, datetime, timedelta

from scripts.metalabel import build_feature_table, walk_forward_splits
from scripts.risk_metrics import path_stats, reshuffle_risk

from Repositories.MarketData.modules.candles import CandleBar
from Repositories.PaperTrading.modules.portfolio import (
    Expectancy,
    PairBook,
    simulate_portfolio,
    turnover_score,
)
from Repositories.PaperTrading.modules.simulator import EntrySignal


def _bar(symbol: str, when: datetime, price: float, low: float, high: float) -> CandleBar:
    return CandleBar(
        exchange="binance",
        symbol=symbol,
        timeframe="4h",
        open_time=when,
        open=price,
        high=high,
        low=low,
        close=price,
        volume=1,
    )


def _daily(symbol: str, when: datetime, price: float) -> CandleBar:
    return CandleBar(
        exchange="binance",
        symbol=symbol,
        timeframe="1d",
        open_time=when,
        open=price,
        high=price + 1,
        low=price - 1,
        close=price,
        volume=1,
    )


def _entry(symbol: str, when: datetime, direction: str = "long") -> EntrySignal:
    stop = 50 if direction == "long" else 150
    return EntrySignal(
        "binance",
        symbol,
        "4h",
        direction,
        when,
        100,
        90,
        4,
        stop,
        9,
        f"{symbol}-{direction}",
        99,
        101,
        "test",
        {},
    )


def _book(symbol: str, when: datetime, direction: str = "long") -> PairBook:
    return PairBook(
        "binance",
        symbol,
        [_entry(symbol, when, direction)],
        {
            "4h": [
                _bar(symbol, when, 100, 90, 110),
                _bar(symbol, when + timedelta(hours=4), 100, 90, 110),
            ],
            "1d": [_daily(symbol, when - timedelta(days=1), 100)],
        },
    )


def test_portfolio_cap_limits_same_time_entries() -> None:
    when = datetime(2024, 1, 1, tzinfo=UTC)
    books = [_book(symbol, when) for symbol in ("AAAUSDT", "BBBUSDT", "CCCUSDT")]
    result = simulate_portfolio(books, risk_fraction=0.05, total_risk_cap=0.12)
    assert len(result.trades) == 2
    assert result.cap_skipped == 1


def test_turnover_funds_the_higher_score_and_skips_a_negative_edge() -> None:
    when = datetime(2024, 1, 1, tzinfo=UTC)
    books = [_book("AAAUSDT", when), _book("ZZZUSDT", when)]
    table = {
        ("binance", "AAAUSDT", "4h"): Expectancy(0.2, 4, 10),
        ("binance", "ZZZUSDT", "4h"): Expectancy(2.0, 4, 10),
        "_min_n": 8,
    }
    assert turnover_score(books[1].entries[0], table) > turnover_score(books[0].entries[0], table)
    picked = simulate_portfolio(
        books, risk_fraction=0.05, total_risk_cap=0.05, allocation="turnover", expectancy=table
    )
    assert [trade.symbol for trade in picked.trades] == ["ZZZUSDT"]
    first = simulate_portfolio(books, risk_fraction=0.05, total_risk_cap=0.05, allocation="fcfs")
    assert [trade.symbol for trade in first.trades] == ["AAAUSDT"]
    negative = {
        ("binance", "AAAUSDT", "4h"): Expectancy(-0.4, 4, 10),
        "_min_n": 8,
    }
    skipped = simulate_portfolio(
        [books[0]],
        risk_fraction=0.01,
        total_risk_cap=0.10,
        allocation="turnover",
        expectancy=negative,
    )
    assert skipped.trades == []
    assert skipped.negative_skipped == 1


def test_reshuffle_of_winning_trades_does_not_ruin() -> None:
    stats = reshuffle_risk([0.5, 0.5, 0.5, 0.5], 0.01, runs=40, seed=3)
    assert stats["p50"] == 0
    assert stats["p_ruin"] == 0
    curve = [
        (datetime(2024, 1, 1, tzinfo=UTC), 100.0),
        (datetime(2024, 1, 2, tzinfo=UTC), 110.0),
        (datetime(2024, 1, 3, tzinfo=UTC), 120.0),
    ]
    assert path_stats(curve)["max_dd"] == 0


def test_walk_forward_training_closes_before_the_embargo() -> None:
    start = datetime(2020, 1, 1, tzinfo=UTC)
    opened = [start + timedelta(days=10 * index) for index in range(20)]
    closed = [item + timedelta(days=1) for item in opened]
    splits = walk_forward_splits(opened, closed, n_splits=5, embargo_days=10)
    assert splits
    for train, test in splits:
        test_start = min(opened[index] for index in test)
        for index in train:
            assert closed[index] <= test_start - timedelta(days=10)
            assert index not in test


def test_volatility_percentile_ignores_later_bars() -> None:
    start = datetime(2024, 1, 1, tzinfo=UTC)
    daily = []
    for index in range(40):
        span = 1 + index
        daily.append(
            CandleBar(
                exchange="binance",
                symbol="ETHUSDT",
                timeframe="1d",
                open_time=start + timedelta(days=index),
                open=100,
                high=100 + span,
                low=100 - span,
                close=100,
                volume=10,
            )
        )
    when = daily[30].close_time
    entry = EntrySignal(
        "binance", "ETHUSDT", "1d", "long", when, 100, 90, 2, 90, 9, "eth",
        99, 101, "test", {"sma_6h": 100, "tfc": "1d", "decision_tfs": ["1d"], "mode_length": 6},
    )
    early = build_feature_table([entry], {"1d": daily}, daily)
    future = CandleBar(
        exchange="binance",
        symbol="ETHUSDT",
        timeframe="1d",
        open_time=start + timedelta(days=90),
        open=100,
        high=500,
        low=1,
        close=100,
        volume=10,
    )
    extended = [*daily, future]
    after = build_feature_table([entry], {"1d": extended}, extended)
    assert early["eth"][0] == after["eth"][0]
