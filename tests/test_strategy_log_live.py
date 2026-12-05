"""The strategy-log live section uses the ledger when it exists, otherwise the seed."""

import json
from pathlib import Path

from scripts.strategy_log_live import (
    SEED_ACCOUNT,
    SEED_TRADES,
    gather,
    render_section,
    seed_summary,
    splice,
    summarize,
)


def test_seed_matches_the_known_forward_snapshot() -> None:
    stats = seed_summary()
    assert stats["realized"] == SEED_ACCOUNT["realized"]
    assert stats["unrealized"] == SEED_ACCOUNT["unrealized"]
    assert stats["equity"] == SEED_ACCOUNT["equity"]
    assert abs(stats["equity"] - (10_000 + stats["realized"] + stats["unrealized"])) < 0.02
    assert len(stats["closed"]) == len(SEED_TRADES)
    assert stats["win_rate"] == 0
    assert stats["max_dd"] is None
    text = render_section(stats)
    assert "ETH" in text
    assert "-1.130" in text


def test_jsonl_replaces_the_seed_and_drawdown_uses_the_equity_path(tmp_path: Path) -> None:
    path = tmp_path / "live_paper_runs.jsonl"
    rows = [
        {"ran_at": "2026-12-01T00:00:00Z", "equity": 10000, "realized_pnl": 0, "unrealized_pnl": 0},
        {
            "ran_at": "2026-12-05T00:00:00Z",
            "equity": 9000,
            "realized_pnl": -1000,
            "unrealized_pnl": 0,
            "closed": [
                {
                    "signal_id": "a",
                    "symbol": "BTCUSDT",
                    "direction": "long",
                    "status": "closed",
                    "R": 1.0,
                    "pnl": 100,
                    "exit_reason": "stop",
                },
                {
                    "signal_id": "b",
                    "symbol": "ETHUSDT",
                    "direction": "short",
                    "status": "closed",
                    "R": -1.0,
                    "pnl": -1100,
                    "exit_reason": "stop",
                },
            ],
        },
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")
    stats = gather(str(path), use_mongo=False)
    assert stats["seed"] is False
    assert stats["win_rate"] == 0.5
    assert stats["equity"] == 9000
    assert stats["max_dd"] == 0.1
    document = "before\n<!-- LIVE_FORWARD_START -->\nold\n<!-- LIVE_FORWARD_END -->\nafter\n"
    updated = splice(document, render_section(stats))
    assert "before" in updated and "after" in updated
    assert "old" not in updated
    assert "50.0%" in updated


def test_trade_pnl_summary_without_snapshots() -> None:
    stats = summarize(
        [
            {"signal_id": "a", "status": "closed", "R": 2, "pnl": 50},
            {"signal_id": "a", "status": "closed", "R": -1, "pnl": -40},
            {"signal_id": "b", "status": "open", "R": 0.5, "pnl": 10},
        ],
        [],
    )
    assert stats["realized"] == -40
    assert stats["unrealized"] == 10
    assert stats["equity"] == 10_000 - 40 + 10
    assert len(stats["closed"]) == 1
