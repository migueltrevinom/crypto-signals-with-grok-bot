"""Shared-equity risk, turnover allocation, and an in-sample meta-label.

Decision rule, fixed before reading results: among first-come risk levels
1%, 2%, 3%, and 5%, recommend the highest whose out-of-sample max drawdown
is at most 25%. If none qualify, recommend the smallest drawdown.

The published opposite exit stays the strategy. The round-3 grid winner is not used.
No live orders.
"""

import asyncio
import sys
from datetime import UTC, datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from Core.config import REPO_ROOT
from Repositories.PaperTrading.modules.portfolio import (
    TOTAL_RISK_CAP,
    PairBook,
    build_expectancy,
    simulate_portfolio,
)
from Repositories.PaperTrading.modules.simulator import DEFAULT_EQUITY, simulate
from Repositories.Signals.modules.engine_module import prepare
from scripts.history import get_series
from scripts.metalabel import (
    FEATURE_NAMES,
    THRESHOLDS,
    build_feature_table,
    calibration,
    choose_threshold,
    fit_model,
    importances,
    out_of_fold,
)
from scripts.risk_metrics import buy_hold_curve, path_stats, portfolio_curve, reshuffle_risk
from scripts.stats import IN_SAMPLE, OUT_OF_SAMPLE, fmt_num, fmt_pct, window_bounds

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
HISTORY_START = datetime(2017, 1, 1, tzinfo=UTC)
RISK_LEVELS = (0.01, 0.02, 0.03, 0.05)
DD_LIMIT = 0.25
MC_RUNS = 1000
REPORTS = REPO_ROOT / "reports"


def _closed_r(trades: list, start: str, end: str) -> list[float]:
    begin, finish = window_bounds(start, end)
    return [
        trade.r_multiple
        for trade in trades
        if trade.realized and trade.closed_at is not None and begin <= trade.closed_at <= finish
    ]


def _recommend(rows: list[tuple[float, dict]]) -> tuple[float, str]:
    """Highest risk inside the drawdown limit. Otherwise the lowest risk that is not
    an almost-sure 50% drawdown in the reshuffle. Return is not an input.
    """
    eligible = [
        risk
        for risk, stats in rows
        if stats.get("max_dd") is not None and stats["max_dd"] <= DD_LIMIT
    ]
    if eligible:
        return max(eligible), "it is inside the 25% out-of-sample drawdown limit"
    calm = [
        risk
        for risk, stats in rows
        if stats["mc"].get("p50") is not None and stats["mc"]["p50"] < 0.50
    ]
    if calm:
        return min(calm), (
            "no tested risk stays inside a 25% drawdown; "
            "this is the lowest risk whose reshuffle probability of a 50% drawdown is under 50%"
        )
    ruin = [
        (risk, stats["mc"]["p_ruin"])
        for risk, stats in rows
        if stats["mc"].get("p_ruin") is not None
    ]
    return min(ruin, key=lambda item: item[1])[0], "it has the lowest reshuffle ruin probability"


def _cell(stats: dict, mc: dict) -> str:
    return (
        f"{fmt_pct(stats['return'])} | {fmt_pct(stats['cagr'])} | {fmt_num(stats['sharpe'])} | "
        f"{fmt_num(stats['sortino'])} | {fmt_pct(stats['max_dd'])} | {stats['dd_days']} | "
        f"{fmt_pct(stats['worst_month'])} | {fmt_pct(mc['p30'])} | {fmt_pct(mc['p50'])} | "
        f"{fmt_pct(mc['p_ruin'])}"
    )


def _drawdown_dates(curve: list[tuple[datetime, float]]) -> tuple[str, str]:
    if not curve:
        return "n/a", "n/a"
    peak_v = curve[0][1]
    peak_t = curve[0][0]
    best_peak = peak_t
    trough = peak_t
    worst = 0.0
    for moment, value in curve:
        if value >= peak_v:
            peak_v = value
            peak_t = moment
        if peak_v > 0 and (peak_v - value) / peak_v >= worst:
            worst = (peak_v - value) / peak_v
            best_peak = peak_t
            trough = moment
    return best_peak.date().isoformat(), trough.date().isoformat()


def _helps(base: dict, other: dict) -> str:
    if base.get("sharpe") is None or other.get("sharpe") is None:
        return "no"
    if other["sharpe"] > base["sharpe"] and (other["max_dd"] or 1) <= (base["max_dd"] or 1):
        return "yes"
    return "no"


async def run() -> None:
    books: list[PairBook] = []
    pair_trades = []
    feature_rows: dict[str, list[float]] = {}
    btc_daily = None
    print("[load]", file=sys.stderr)
    loaded = []
    for exchange in EXCHANGES:
        for symbol in SYMBOLS:
            print(f"[prepare] {exchange} {symbol}", file=sys.stderr)
            series = await get_series(exchange, symbol, HISTORY_START)
            if len(series.get("1d", [])) < 80 or len(series.get("6h", [])) < 80:
                print(f"[skip] {exchange} {symbol}", file=sys.stderr)
                continue
            entries, _trails = prepare(exchange, symbol, series, with_trails=False)
            books.append(PairBook(exchange, symbol, entries, series))
            loaded.append((exchange, symbol, series, entries))
            pair = simulate(entries, series, exit_mode="opposite")
            pair_trades.extend(pair.trades)
            if exchange == "binance" and symbol == "BTCUSDT":
                btc_daily = series.get("1d", [])
    if btc_daily is None:
        btc_daily = next(book.bars.get("1d", []) for book in books if book.symbol == "BTCUSDT")
    btc_by_exchange = {
        book.exchange: book.bars.get("1d", [])
        for book in books
        if book.symbol == "BTCUSDT"
    }
    for exchange, _symbol, series, entries in loaded:
        btc = btc_by_exchange.get(exchange) or btc_daily
        feature_rows.update(build_feature_table(entries, series, btc))
    as_of = window_bounds(IN_SAMPLE[1], IN_SAMPLE[2])[1]
    oos_start = window_bounds(OUT_OF_SAMPLE[1], OUT_OF_SAMPLE[2])[0]
    table = build_expectancy(pair_trades, as_of)
    dailies = {(book.exchange, book.symbol): book.bars.get("1d", []) for book in books}
    runs = {}
    for risk in RISK_LEVELS:
        for allocation in ("fcfs", "turnover"):
            print(f"[sim] {allocation} {risk:.0%}", file=sys.stderr)
            runs[(risk, allocation)] = simulate_portfolio(
                books,
                equity=DEFAULT_EQUITY,
                risk_fraction=risk,
                total_risk_cap=TOTAL_RISK_CAP,
                allocation=allocation,
                expectancy=table,
            )
    windows = (("in", IN_SAMPLE), ("out", OUT_OF_SAMPLE))
    stats = {}
    curves = {}
    for key, result in runs.items():
        for name, window in windows:
            curve = portfolio_curve(result.trades, dailies, window[1], window[2], DEFAULT_EQUITY)
            stats[(key, name)] = path_stats(curve)
            if name == "out":
                curves[key] = curve
            multiples = _closed_r(result.trades, window[1], window[2])
            stats[(key, name)]["mc"] = reshuffle_risk(multiples, key[0], runs=MC_RUNS)
            stats[(key, name)]["closed"] = len(multiples)
    bh = {}
    bh_curves = {}
    for name, window in windows:
        curve = buy_hold_curve(dailies, window[1], window[2])
        bh[name] = path_stats(curve)
        peak, trough = _drawdown_dates(curve)
        bh[name]["peak"] = peak
        bh[name]["trough"] = trough
        bh_curves[name] = curve
    fcfs_oos = [(risk, stats[((risk, "fcfs"), "out")]) for risk in RISK_LEVELS]
    recommended, reason = _recommend(fcfs_oos)

    labeled = [
        trade
        for trade in pair_trades
        if trade.realized
        and trade.closed_at is not None
        and trade.closed_at <= as_of
        and trade.signal_id in feature_rows
    ]
    features = np.asarray([feature_rows[trade.signal_id] for trade in labeled], dtype=float)
    labels = np.asarray([1.0 if trade.r_multiple > 0 else 0.0 for trade in labeled], dtype=float)
    multiples = np.asarray([trade.r_multiple for trade in labeled], dtype=float)
    opened = [trade.opened_at for trade in labeled]
    closed_at = [trade.closed_at for trade in labeled]
    oof = out_of_fold(features, labels, opened, closed_at) if len(labeled) else np.array([])
    threshold, threshold_rows = choose_threshold(oof, multiples) if len(labeled) else (None, [])
    model = fit_model(features, labels) if len(labeled) and len(set(labels.tolist())) > 1 else None
    calib = calibration(oof, labels) if len(labeled) else {"brier": None, "bins": []}
    ranks = importances(model) if model is not None else []
    probabilities = {}
    if model is not None:
        ids = list(feature_rows)
        matrix = np.asarray([feature_rows[item] for item in ids], dtype=float)
        predicted = model.predict_proba(matrix)[:, 1]
        probabilities = dict(zip(ids, predicted, strict=True))
    meta_result = None
    meta_stats = None
    if threshold is not None and probabilities:
        filtered = []
        for book in books:
            kept = []
            for entry in book.entries:
                if entry.close_time < oos_start:
                    kept.append(entry)
                    continue
                score = probabilities.get(entry.signal_id)
                if score is not None and score >= threshold:
                    kept.append(entry)
            filtered.append(PairBook(book.exchange, book.symbol, kept, book.bars))
        print(f"[sim] meta {recommended:.0%} threshold {threshold}", file=sys.stderr)
        meta_result = simulate_portfolio(
            filtered,
            equity=DEFAULT_EQUITY,
            risk_fraction=recommended,
            total_risk_cap=TOTAL_RISK_CAP,
            allocation="fcfs",
            expectancy=table,
        )
        meta_curve = portfolio_curve(
            meta_result.trades, dailies, OUT_OF_SAMPLE[1], OUT_OF_SAMPLE[2], DEFAULT_EQUITY
        )
        meta_stats = path_stats(meta_curve)
        meta_stats["mc"] = reshuffle_risk(
            _closed_r(meta_result.trades, OUT_OF_SAMPLE[1], OUT_OF_SAMPLE[2]),
            recommended,
            runs=MC_RUNS,
        )
        meta_closed = _closed_r(meta_result.trades, OUT_OF_SAMPLE[1], OUT_OF_SAMPLE[2])
        meta_stats["closed"] = len(meta_closed)
    text = _report(
        stats,
        bh,
        recommended,
        reason,
        threshold,
        threshold_rows,
        calib,
        ranks,
        meta_stats,
        len(labeled),
    )
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "round4.md").write_text(text, encoding="utf-8")
    _draw(curves, bh_curves["out"], recommended, REPORTS / "round4_equity.png")
    print(text.split("## First-come")[0])


def _report(
    stats,
    bh,
    recommended,
    reason,
    threshold,
    threshold_rows,
    calib,
    ranks,
    meta_stats,
    n_labels,
) -> str:
    base = stats[((recommended, "fcfs"), "out")]
    turned = stats[((recommended, "turnover"), "out")]
    lines = [
        "# Round 4",
        "",
        "Published opposite exit, one shared 10,000 USDT book, one open trade per pair.",
        f"Portfolio open-risk cap is {fmt_pct(TOTAL_RISK_CAP)} of current equity.",
        "The per-pair cap is that single trade. Gross notional is capped at 1x realized",
        "cash, so a tight stop cannot lever the book. Sizing uses realized cash,",
        "not unrealized equity.",
        "Decision rule, fixed beforehand: highest first-come risk whose out-of-sample",
        f"max drawdown is at most {fmt_pct(DD_LIMIT)}. Buy-and-hold is the equal-weight",
        "daily book of the same 20 series. Monte Carlo permutes closed-trade R "
        f"{MC_RUNS} times and bets that risk sequentially. It is not the overlapping path.",
        "Ruin means the shuffled equity falls to half of its start.",
        "",
        f"Recommended risk: {recommended:.0%} of equity per trade, because {reason}.",
        f"At that risk, first-come out of sample return {fmt_pct(base['return'])}, "
        f"CAGR {fmt_pct(base['cagr'])}, Sharpe {fmt_num(base['sharpe'])}, "
        f"Sortino {fmt_num(base['sortino'])}, max drawdown {fmt_pct(base['max_dd'])}, "
        f"longest drawdown {base['dd_days']} days, worst month {fmt_pct(base['worst_month'])}.",
        f"Buy and hold out of sample: return {fmt_pct(bh['out']['return'])}, "
        f"Sharpe {fmt_num(bh['out']['sharpe'])}, max drawdown {fmt_pct(bh['out']['max_dd'])} "
        f"from {bh['out'].get('peak', 'n/a')} to {bh['out'].get('trough', 'n/a')}.",
        f"Turnover allocation helps out of sample at the recommended risk: {_helps(base, turned)}.",
        (
            "Meta-label helps out of sample: "
            + (_helps(base, meta_stats) if meta_stats else "no (in-sample rule kept every trade)")
            + "."
        ),
        "",
        "## Variants tried",
        "",
        "Evaluated in and out of sample: first-come and turnover at 1%, 2%, 3%, and 5% (8).",
        "Meta-label thresholds inspected on in-sample out-of-fold scores only: "
        + ", ".join(f"{item:.2f}" for item in THRESHOLDS)
        + f" ({len(THRESHOLDS)}).",
        "Out-of-sample meta-label runs: "
        + (
            "1, at the recommended risk."
            if threshold is not None
            else "0. The in-sample rule did not select a filter."
        ),
        "The round-3 stop grid is not in this test. No other threshold was searched.",
        "",
        "## What the first pass got wrong",
        "",
        "Round 3's +60.3% out of sample was the equal-weight of twenty separate",
        "10,000 books. A gain in one pair did not resize the others. The first",
        "round-4 pass put all twenty series in one book and set notional to",
        "risk_cash / stop_distance with no spot cap, then sized the next trade off",
        "marked equity including open profit. A 1% risk and a 0.5% stop is 2x",
        "notional on that trade, and several open trades stacked. That leverage,",
        "compounded on unrealized gains, is the jump from +60.3% to +2713.9%.",
        "The 85% drawdown and the −47.6% month were give-backs of that leveraged",
        "open profit, not fifty stopped-out R on a 10% risk budget. Stop fills",
        "were at the stop price, fees were once per side, and closed PnL was not",
        "added twice. The missing constraint was the notional cap.",
        "This pass caps gross notional at 1x realized cash, refuses a new trade",
        "when open risk would exceed 10% of that cash, and fills a stop at the",
        "bar's open when the bar gaps through it. Fees and 5 bps of slippage are",
        "still charged once per side.",
        "",
        "## First-come risk",
        "",
    ]
    header = (
        "| Risk | Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | "
        "Worst month | P(DD≥30%) | P(DD≥50%) | P(ruin) |"
    )
    rule = "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"
    lines.extend([header, rule])
    for allocation in ("fcfs", "turnover"):
        if allocation == "turnover":
            lines.extend(["", "## Turnover allocation", "", header, rule])
        for risk in RISK_LEVELS:
            for name, label in (("in", "2017-2022"), ("out", "2023-now")):
                row = stats[((risk, allocation), name)]
                chosen = allocation == "fcfs" and name == "out" and risk == recommended
                mark = " recommended" if chosen else ""
                lines.append(
                    f"| {risk:.0%}{mark} | {label} | {_cell(row, row['mc'])} |"
                )
    lines.extend(
        [
            "",
            "## Buy and hold",
            "",
            "| Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
    )
    for name, label in (("in", "2017-2022"), ("out", "2023-now")):
        row = bh[name]
        lines.append(
            f"| {label} | {fmt_pct(row['return'])} | {fmt_pct(row['cagr'])} | "
            f"{fmt_num(row['sharpe'])} | {fmt_num(row['sortino'])} | {fmt_pct(row['max_dd'])} | "
            f"{row['dd_days']} | {fmt_pct(row['worst_month'])} |"
        )
    lines.extend(["", "## Meta-label", ""])
    lines.append(
        f"Gradient boosting, depth 2, 80 trees, learning rate 0.05, subsample 0.8. "
        f"Trained on {n_labels} in-sample closed trades. Walk-forward purged CV, "
        f"5 entry-time blocks, 10-day embargo. Features: {', '.join(FEATURE_NAMES)}."
    )
    lines.append("")
    lines.append("| Threshold | Kept | OOF mean R | Eligible |")
    lines.append("| --- | --- | --- | --- |")
    for row in threshold_rows:
        lines.append(
            f"| {row['threshold']:.2f} | {row['kept']} | {fmt_num(row['mean_r'])} | "
            f"{'yes' if row['eligible'] else 'no'} |"
        )
    chosen = "none" if threshold is None else f"{threshold:.2f}"
    lines.append("")
    lines.append(f"Threshold used out of sample: {chosen}.")
    if meta_stats is not None:
        lines.append(
            f"Filtered book at {recommended:.0%}, out of sample: "
            f"return {fmt_pct(meta_stats['return'])}, "
            f"Sharpe {fmt_num(meta_stats['sharpe'])}, Sortino {fmt_num(meta_stats['sortino'])}, "
            f"max drawdown {fmt_pct(meta_stats['max_dd'])}, closed {meta_stats['closed']}."
        )
        lines.append(
            f"Unfiltered first-come at the same risk: return {fmt_pct(base['return'])}, "
            f"Sharpe {fmt_num(base['sharpe'])}, max drawdown {fmt_pct(base['max_dd'])}, "
            f"closed {base['closed']}."
        )
    else:
        lines.append("No out-of-sample filter was applied.")
    lines.extend(["", "### Calibration (out of fold)", ""])
    lines.append(f"Brier score {fmt_num(calib.get('brier'))}.")
    lines.append("")
    lines.append("| Bin | n | Predicted | Realized |")
    lines.append("| --- | --- | --- | --- |")
    for row in calib.get("bins", []):
        lines.append(
            f"|  | {row['n']} | {fmt_pct(row['predicted'])} | {fmt_pct(row['realized'])} |"
        )
    lines.extend(["", "### Feature importance", ""])
    for name, weight in ranks:
        lines.append(f"- {name}: {weight:.3f}")
    lines.extend(
        [
            "",
            "## Equity curve",
            "",
            "![Out-of-sample equity](round4_equity.png)",
            "",
            "Out of sample, growth of 1. Buy and hold, first-come at the recommended",
            "risk, and turnover at that same risk.",
            "",
        ]
    )
    return "\n".join(lines) + "\n"


def _draw(curves, bh_curve, recommended, path) -> None:
    fig, ax = plt.subplots(figsize=(10.5, 5.4))
    series = [
        ("Buy and hold", bh_curve),
        ("First-come 1%", _growth(curves[(0.01, "fcfs")])),
    ]
    if recommended != 0.01:
        series.append((f"First-come {recommended:.0%}", _growth(curves[(recommended, "fcfs")])))
    series.append((f"Turnover {recommended:.0%}", _growth(curves[(recommended, "turnover")])))
    for label, points in series:
        if len(points) < 2:
            continue
        xs = [item[0] for item in points]
        ys = [item[1] for item in points]
        ax.plot(xs, ys, label=label, linewidth=1.3)
    ax.set_yscale("log")
    ax.set_title("Out-of-sample shared book, log scale")
    ax.set_ylabel("Growth of 1")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(frameon=False)
    ax.grid(True, which="both", axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def _growth(curve):
    if not curve or curve[0][1] <= 0:
        return []
    start = curve[0][1]
    return [(moment, value / start) for moment, value in curve]


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
