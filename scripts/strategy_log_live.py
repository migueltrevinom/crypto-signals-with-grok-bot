"""Refresh the live paper section of docs/STRATEGY_LOG.md.

Reads `live_paper_runs.jsonl` when that file exists (one JSON object per line:
a trade, or a run summary with equity). With `--mongo`, reads the
`live_paper_trades` collection live_paper writes. If neither source is
available, the section stays the seeded forward snapshot.
"""

import argparse
import json
import os
from pathlib import Path

from Core.config import REPO_ROOT

LOG_PATH = REPO_ROOT / "docs" / "STRATEGY_LOG.md"
BEGIN = "<!-- LIVE_FORWARD_START -->"
END = "<!-- LIVE_FORWARD_END -->"
START_EQUITY = 10_000.0
JSONL_CANDIDATES = (
    REPO_ROOT / "live_paper_runs.jsonl",
    REPO_ROOT / "reports" / "live_paper_runs.jsonl",
)

# Known forward book as of 2026-12-05 00:03 UTC. The ledger had not been
# copied into this repo; these six closes and the account totals are the seed.
SEED_AS_OF = "2026-12-05 00:03 UTC"
SEED_TRADES = [
    {"symbol": "ETH", "direction": "short", "exit_reason": "stop", "R": -1.13, "status": "closed"},
    {"symbol": "ETH", "direction": "short", "exit_reason": "stop", "R": -1.13, "status": "closed"},
    {"symbol": "ARB", "direction": "short", "exit_reason": "stop", "R": -1.09, "status": "closed"},
    {"symbol": "ARB", "direction": "short", "exit_reason": "stop", "R": -1.08, "status": "closed"},
    {"symbol": "ARB", "direction": "long", "exit_reason": "stop", "R": -1.02, "status": "closed"},
    {"symbol": "ARB", "direction": "long", "exit_reason": "stop", "R": -1.02, "status": "closed"},
]
SEED_ACCOUNT = {
    "as_of": SEED_AS_OF,
    "realized": -646.15,
    "unrealized": 4294.82,
    "equity": 13648.67,
    "open_count": 8,
    "open_note": "ARB, BTC, ETH, and SOL shorts on Binance and KuCoin",
}


def _r(trade: dict) -> float | None:
    for key in ("R", "r_multiple", "r"):
        if trade.get(key) is not None:
            return float(trade[key])
    return None


def _closed(trade: dict) -> bool:
    if trade.get("status") == "closed" or trade.get("realized") is True:
        return True
    if trade.get("status") == "open" or trade.get("realized") is False:
        return False
    return bool(trade.get("closed_at"))


def _pnl(trade: dict) -> float | None:
    if trade.get("pnl") is None:
        return None
    return float(trade["pnl"])


def load_jsonl(path: Path) -> tuple[list[dict], list[dict]]:
    trades: list[dict] = []
    snapshots: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict):
            continue
        if isinstance(row.get("closed"), list) or isinstance(row.get("open_positions"), list):
            snapshots.append(row)
            trades.extend(row.get("closed") or [])
            trades.extend(row.get("open_positions") or [])
        elif "equity" in row and ("realized_pnl" in row or "realized" in row):
            snapshots.append(row)
        else:
            trades.append(row)
    return trades, snapshots


def dedupe(trades: list[dict]) -> list[dict]:
    keyed: dict[str, dict] = {}
    loose: list[dict] = []
    for trade in trades:
        signal_id = trade.get("signal_id")
        if signal_id:
            keyed[str(signal_id)] = trade
        else:
            loose.append(trade)
    return list(keyed.values()) + loose


def max_drawdown(equities: list[float]) -> float | None:
    if len(equities) < 2:
        return None
    peak = equities[0]
    worst = 0.0
    for value in equities:
        peak = max(peak, value)
        if peak > 0:
            worst = max(worst, (peak - value) / peak)
    return worst


def summarize(trades: list[dict], snapshots: list[dict]) -> dict:
    trades = dedupe(trades)
    closed = [trade for trade in trades if _closed(trade)]
    opens = [trade for trade in trades if not _closed(trade)]
    rs = [value for value in (_r(trade) for trade in closed) if value is not None]
    wins = [value for value in rs if value > 0]
    realized_rows = [_pnl(trade) for trade in closed]
    unreal_rows = [_pnl(trade) for trade in opens]
    realized = sum(value for value in realized_rows if value is not None)
    unrealized = sum(value for value in unreal_rows if value is not None)
    equity = None
    equities: list[float] = []
    as_of = None
    for snap in snapshots:
        if snap.get("equity") is not None:
            equities.append(float(snap["equity"]))
            equity = float(snap["equity"])
        if snap.get("realized_pnl") is not None:
            realized = float(snap["realized_pnl"])
        elif snap.get("realized") is not None and "equity" in snap:
            realized = float(snap["realized"])
        if snap.get("unrealized_pnl") is not None:
            unrealized = float(snap["unrealized_pnl"])
        elif snap.get("unrealized") is not None and "equity" in snap:
            unrealized = float(snap["unrealized"])
        as_of = snap.get("ran_at") or snap.get("as_of") or as_of
    if equity is None:
        equity = START_EQUITY + realized + unrealized
    if not equities and equity is not None:
        equities = [START_EQUITY, equity]
    return {
        "as_of": as_of,
        "closed": closed,
        "open_count": len(opens) if opens else None,
        "win_rate": (len(wins) / len(rs)) if rs else None,
        "avg_r": (sum(rs) / len(rs)) if rs else None,
        "realized": realized,
        "unrealized": unrealized,
        "equity": equity,
        "max_dd": max_drawdown(equities) if len(snapshots) >= 2 else None,
    }


def seed_summary() -> dict:
    return {
        "as_of": SEED_ACCOUNT["as_of"],
        "closed": SEED_TRADES,
        "open_count": SEED_ACCOUNT["open_count"],
        "open_note": SEED_ACCOUNT["open_note"],
        "win_rate": 0.0,
        "avg_r": sum(trade["R"] for trade in SEED_TRADES) / len(SEED_TRADES),
        "realized": SEED_ACCOUNT["realized"],
        "unrealized": SEED_ACCOUNT["unrealized"],
        "equity": SEED_ACCOUNT["equity"],
        "max_dd": None,
        "seed": True,
    }


def _fmt_r(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.3f}"


def _fmt_pct(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def _fmt_num(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:,.2f}"


def render_section(stats: dict) -> str:
    lines = [
        f"As of {stats.get('as_of') or 'n/a'}.",
        "",
        "| | |",
        "| --- | --- |",
        f"| Closed trades | {len(stats['closed'])} |",
        f"| Win rate | {_fmt_pct(stats['win_rate'])} |",
        f"| Avg R | {_fmt_r(stats['avg_r'])} |",
        f"| Realized P&L | {_fmt_num(stats['realized'])} |",
        f"| Unrealized P&L | {_fmt_num(stats['unrealized'])} |",
        f"| Equity | {_fmt_num(stats['equity'])} |",
        f"| Max drawdown so far | {_fmt_pct(stats['max_dd'])} |",
        "| Open positions | "
        + (str(stats["open_count"]) if stats.get("open_count") is not None else "n/a")
        + " |",
        "",
    ]
    if stats.get("open_note"):
        lines.append(stats["open_note"] + ".")
        lines.append("")
    if stats.get("seed"):
        lines.append(
            "Max drawdown is n/a: this seed is one account snapshot, not an equity path."
        )
        lines.append("")
    lines.append("| Symbol | Side | Exit | R |")
    lines.append("| --- | --- | --- | --- |")
    for trade in stats["closed"]:
        lines.append(
            f"| {trade.get('symbol', 'n/a')} | {trade.get('direction', 'n/a')} | "
            f"{trade.get('exit_reason') or 'n/a'} | {_fmt_r(_r(trade))} |"
        )
    if not stats["closed"]:
        lines.append("| n/a | n/a | n/a | n/a |")
    return "\n".join(lines) + "\n"


def splice(document: str, section: str) -> str:
    if BEGIN not in document or END not in document:
        raise SystemExit(f"{LOG_PATH} is missing the live-forward markers")
    head, rest = document.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{BEGIN}\n{section}{END}{tail}"


def _jsonl_path(explicit: str | None) -> Path | None:
    if explicit:
        path = Path(explicit)
        return path if path.exists() else None
    env = os.environ.get("LIVE_PAPER_RUNS")
    if env and Path(env).exists():
        return Path(env)
    for candidate in JSONL_CANDIDATES:
        if candidate.exists():
            return candidate
    return None


async def _load_mongo() -> list[dict]:
    url = os.environ.get("MONGODB_URL")
    if not url:
        return []
    from motor.motor_asyncio import AsyncIOMotorClient

    db_name = os.environ.get("MONGODB_DB", "crypto_signals")
    client = AsyncIOMotorClient(url, serverSelectionTimeoutMS=400)
    try:
        await client.admin.command("ping")
        cursor = client[db_name]["live_paper_trades"].find({})
        return await cursor.to_list(length=10_000)
    except Exception:
        return []
    finally:
        client.close()


def gather(jsonl: str | None, use_mongo: bool) -> dict:
    path = _jsonl_path(jsonl)
    trades: list[dict] = []
    snapshots: list[dict] = []
    if path is not None:
        trades, snapshots = load_jsonl(path)
    elif use_mongo:
        import asyncio

        trades = asyncio.run(_load_mongo())
    if trades or snapshots:
        stats = summarize(trades, snapshots)
        stats["seed"] = False
        return stats
    return seed_summary()


def main() -> None:
    parser = argparse.ArgumentParser(description="Update the live section of the strategy log")
    parser.add_argument("--jsonl", default=None, help="Path to live_paper_runs.jsonl")
    parser.add_argument("--mongo", action="store_true", help="Read live_paper_trades when no jsonl")
    parser.add_argument(
        "--write", action="store_true", help="Replace the marked section in the log"
    )
    parser.add_argument("--log", default=str(LOG_PATH))
    args = parser.parse_args()
    stats = gather(args.jsonl, args.mongo)
    section = render_section(stats)
    print(section, end="")
    if args.write:
        path = Path(args.log)
        path.write_text(splice(path.read_text(encoding="utf-8"), section), encoding="utf-8")


if __name__ == "__main__":
    main()
