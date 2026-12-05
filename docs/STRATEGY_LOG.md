# Strategy log

Every future experiment must add a row to the table below in the same pull request. Use the same columns. Copy numbers from the report or the PR body. If a figure was not published, write `n/a`. Do not fill a cell from memory.

Dates are the pull-request merge dates. Round names follow the report files: the no-exit backtest is round 1 (PR #2), the exit comparison is round 2 (PR #3, `reports/exit_variants.md`), the 72-variant stop grid is round 3 (`reports/round3.md`), and the shared-book risk test is round 4 (`reports/round4.md`).

## Current algorithm

This is the paper config adopted after round 4. It places no live orders.

Entries are time@mode. A mode is a flat wick level confirmed on a closed candle, and a trading block is a higher-timeframe consolidation extreme broken by a lower-timeframe close. The decision timeframes are 1w, 3d, and 1d. The trend filter is the 6h 70 SMA: longs must be above it and shorts below it. The ladder the signal can come from is 4h, 6h, 8h, 1d, 3d, 1w, and 1M, and the timeframe in control is the lowest ladder timeframe with an active mode. 1M is rebuilt from daily bars on the Binance calendar. The ATR multiple used to confirm a mode stays at the prototype reading, 0.7. The protective stop stays 0.25 ATR beyond the nearer of the mode level and the signal-bar wick.

The exit is the opposite-signal rule. An opposite confirmed signal closes the open trade and may reverse. One position per pair. A same-direction signal while that pair is open is blocked.

Risk is 1% of realized cash per trade, not of marked equity. A new trade is opened only when its full risk unit fits under the 10% open-risk cap. Gross notional of open trades is capped at 1x realized cash, so a tight stop cannot lever the account. If a bar opens through the stop, the exit fills at that open; otherwise it fills at the stop. Fees are 0.1% taker per side and slippage is 5 bps, each charged once per side.

The historical comparison book is 10 USDT pairs on Binance and KuCoin (20 series), 10,000 USDT to start, in-sample 2017–2022 and out-of-sample 2023 onward. The live forward book is narrower and is recorded in the last section.

## Experiment log

Columns are in-sample then out-of-sample. Return, Sharpe, and max drawdown are the portfolio figures published for that variant. Win rate and expectancy are closed trades only, and only where the report published them.

| Round | Date | Variant | IS return | IS Sharpe | IS max DD | IS win | IS exp | OOS return | OOS Sharpe | OOS max DD | OOS win | OOS exp | Verdict | Reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 2026-11-19 | No forced exit; one open trade blocks later signals | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | Rejected | Open trades were marked as the strategy return and blocked years of later signals. PR #2: Binance BNB in-sample +2568.2% on 2 trades, avg R 1289; Binance BTC in-sample +83.3% (17 trades, avg R 5.92) and no 2023+ trades. |
| 2 | 2026-11-19 | Exit: baseline (fixed stop or two closes) | 480.6% | 0.99 | n/a | n/a | n/a | 62.9% | 0.51 | n/a | n/a | n/a | Rejected | Equal-weight book did not beat buy-and-hold Sharpe out of sample (0.51 vs 0.59). Binance BTC closed 27 in-sample trades at 0.0% win rate, avg R -0.94. |
| 2 | 2026-11-19 | Exit: trail to confirmed swing or block | 93.6% | 0.97 | n/a | n/a | n/a | -16.0% | -0.30 | n/a | n/a | n/a | Rejected | Lost out of sample. Sortino beat buy-and-hold in-sample only (1.73 vs 1.57). |
| 2 | 2026-11-19 | Exit: opposite confirmed signal | 411.2% | 1.82 | n/a | n/a | n/a | 60.3% | 0.92 | n/a | 20.0% | 0.32 | Adopted | Only exit that beat equal-weight buy-and-hold Sharpe out of sample (0.92 vs 0.59). Return 60.3% was still below buy-and-hold 97.0%. |
| 2 | 2026-11-19 | Exit: two closes only | 402.5% | 0.93 | n/a | n/a | n/a | 63.7% | 0.52 | n/a | n/a | n/a | Rejected | Did not beat buy-and-hold Sharpe out of sample (0.52 vs 0.59). |
| 2 | 2026-11-19 | Exit: stop, trail, opposite, and two closes | 84.1% | 0.91 | n/a | n/a | n/a | -18.7% | -0.37 | n/a | n/a | n/a | Rejected | Lost out of sample. Sortino beat buy-and-hold in-sample only (1.60 vs 1.57). |
| 4 | 2026-11-30 | Shared book, 1% risk, uncapped notional, sized on marked equity | n/a | n/a | n/a | n/a | n/a | 2713.9% | n/a | 85% | n/a | n/a | Rejected | Notional was risk divided by stop distance, and new trades were sized on unrealized equity. The 85% drawdown and -47.6% worst month were give-backs of that leverage, not a 10% risk budget. |
| 4 | 2026-11-30 | First-come, 1% risk, 1x notional, realized cash | 28843.0% | 1.92 | 32.9% | n/a | n/a | 548.5% | 1.23 | 35.6% | n/a | n/a | Adopted | Highest risk whose reshuffle chance of a 50% drawdown stays under 50% (12.7%). No tested risk stayed inside a 25% out-of-sample drawdown. |
| 4 | 2026-11-30 | First-come, 2% risk, 1x notional | 17198.4% | 1.68 | 33.9% | n/a | n/a | 485.0% | 1.10 | 40.7% | n/a | n/a | Rejected | Out-of-sample max drawdown 40.7%, and 97.0% of reshuffles reach a 50% drawdown. |
| 4 | 2026-11-30 | First-come, 3% risk, 1x notional | 7232.0% | 1.45 | 56.5% | n/a | n/a | 1116.7% | 1.32 | 50.6% | n/a | n/a | Rejected | Higher out-of-sample return and Sharpe than 1%, with a 50.6% max drawdown and a 99.5% reshuffle chance of a 50% drawdown. |
| 4 | 2026-11-30 | First-come, 5% risk, 1x notional | 15378.2% | 1.56 | 48.6% | n/a | n/a | 125.5% | 0.64 | 77.8% | n/a | n/a | Rejected | Out-of-sample max drawdown 77.8%. Reshuffle chance of a 50% drawdown is 100%, ruin probability 80.5%. |
| 4 | 2026-11-30 | Turnover allocation, 1% risk | 24306.4% | 1.85 | 35.1% | n/a | n/a | 310.3% | 0.96 | 40.6% | n/a | n/a | Rejected | At the adopted 1% risk, out-of-sample Sharpe 0.96 is below first-come 1.23. |
| 4 | 2026-11-30 | Turnover allocation, 2% risk | 5715.6% | 1.43 | 49.2% | n/a | n/a | 328.4% | 0.95 | 44.8% | n/a | n/a | Rejected | Out-of-sample Sharpe 0.95 is below first-come at 2% (1.10). |
| 4 | 2026-11-30 | Turnover allocation, 3% risk | 9450.5% | 1.47 | 55.1% | n/a | n/a | 97.3% | 0.59 | 56.6% | n/a | n/a | Rejected | Out-of-sample Sharpe 0.59 versus buy-and-hold 0.57, and below first-come at 3% (1.32). |
| 4 | 2026-11-30 | Turnover allocation, 5% risk | 3444.1% | 1.17 | 68.7% | n/a | n/a | 304.3% | 0.88 | 66.3% | n/a | n/a | Rejected | Does not beat first-come risk control. Reshuffle ruin probability 36.1%. |
| 4 | 2026-11-30 | Meta-label, P >= 0.20, first-come 1% | n/a | n/a | n/a | n/a | n/a | 77.7% | 0.55 | 41.0% | n/a | n/a | Rejected | In-sample out-of-fold mean R at 0.20 was 1.08, but out of sample Sharpe fell from 1.23 to 0.55. Top bin predicted 36.8% and realized 24.3%. |


Round 3 tested 72 stop and filter combinations on the opposite exit (3 anchors × 3 ATR buffers × SMA on or off × long-only or long and short × confluence 1 or 2 of 1w/3d/1d). Max drawdown was not published for these rows. The published-stop row is the round-2 exit, kept. The other 72 were not adopted. Picking the best out-of-sample Sharpe of 72 biases that Sharpe upward.

| Round | Date | Variant | IS return | IS Sharpe | IS max DD | IS win | IS exp | OOS return | OOS Sharpe | OOS max DD | OOS win | OOS exp | Verdict | Reason |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 2026-11-19 | published stop | 411.2% | 1.82 | n/a | n/a | n/a | 60.3% | 0.92 | n/a | 20.0% | 0.32 | Adopted | Round-2 published stop kept; OOS Sharpe 0.92 beat buy-and-hold 0.59. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA on / long+short / 1 of 3 | 97.8% | 1.85 | n/a | n/a | n/a | 24.5% | 1.10 | n/a | 25.9% | 0.17 | Rejected | Best of 72 by OOS Sharpe; the max of 72 is snooping-biased and was not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA on / long+short / 1 of 3 | 124.8% | 1.83 | n/a | n/a | n/a | 30.0% | 1.08 | n/a | 25.5% | 0.21 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA on / long+short / 1 of 3 | 179.0% | 1.93 | n/a | n/a | n/a | 36.1% | 1.08 | n/a | 25.3% | 0.25 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA on / long+short / 1 of 3 | 155.3% | 1.83 | n/a | n/a | n/a | 38.0% | 1.07 | n/a | 25.0% | 0.25 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA on / long+short / 1 of 3 | 265.9% | 1.91 | n/a | n/a | n/a | 49.4% | 1.04 | n/a | 23.2% | 0.31 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA on / long+short / 1 of 3 | 518.5% | 1.94 | n/a | n/a | n/a | 73.7% | 1.01 | n/a | 19.9% | 0.38 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA on / long+short / 2 of 3 | 188.9% | 1.58 | n/a | n/a | n/a | 46.6% | 0.98 | n/a | 22.3% | 0.46 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA on / long+short / 2 of 3 | 135.9% | 1.57 | n/a | n/a | n/a | 33.4% | 0.97 | n/a | 24.7% | 0.37 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA on / long+short / 2 of 3 | 363.4% | 1.68 | n/a | n/a | n/a | 62.8% | 0.94 | n/a | 17.9% | 0.53 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA on / long+short / 2 of 3 | 105.6% | 1.46 | n/a | n/a | n/a | 29.8% | 0.94 | n/a | 24.6% | 0.36 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA on / long+short / 2 of 3 | 75.5% | 1.45 | n/a | n/a | n/a | 18.8% | 0.88 | n/a | 25.6% | 0.23 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA on / long+short / 2 of 3 | 93.5% | 1.47 | n/a | n/a | n/a | 22.8% | 0.88 | n/a | 25.0% | 0.28 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA off / long+short / 2 of 3 | 171.4% | 1.41 | n/a | n/a | n/a | 40.5% | 0.77 | n/a | 26.3% | 0.26 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA off / long+short / 2 of 3 | 122.5% | 1.42 | n/a | n/a | n/a | 27.5% | 0.76 | n/a | 28.2% | 0.18 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA on / long+short / 1 of 3 | n/a | -0.34 | n/a | n/a | n/a | 35.3% | 0.73 | n/a | 21.8% | 0.33 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA off / long+short / 1 of 3 | 163.1% | 1.71 | n/a | n/a | n/a | 23.0% | 0.71 | n/a | 30.4% | 0.08 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA on / long+short / 2 of 3 | 313.8% | 1.76 | n/a | n/a | n/a | 36.3% | 0.70 | n/a | 19.6% | 0.45 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA on / long+short / 2 of 3 | 126.0% | 1.40 | n/a | n/a | n/a | 30.7% | 0.69 | n/a | 21.6% | 0.37 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA off / long+short / 2 of 3 | 321.6% | 1.49 | n/a | n/a | n/a | 49.5% | 0.68 | n/a | 21.7% | 0.33 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA off / long+short / 1 of 3 | 245.8% | 1.66 | n/a | n/a | n/a | 31.6% | 0.67 | n/a | 28.9% | 0.12 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA on / long+short / 1 of 3 | 332.9% | 1.57 | n/a | n/a | n/a | 35.6% | 0.63 | n/a | 19.5% | 0.33 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA off / long+short / 2 of 3 | 71.3% | 1.30 | n/a | n/a | n/a | 15.4% | 0.62 | n/a | 28.7% | 0.11 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA off / long+short / 2 of 3 | 111.1% | 1.30 | n/a | n/a | n/a | 22.4% | 0.59 | n/a | 26.8% | 0.15 | Rejected | Beat OOS Sharpe in a 72-variant grid; published stop was kept. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA off / long+short / 2 of 3 | 95.4% | 1.36 | n/a | n/a | n/a | 16.4% | 0.53 | n/a | 27.8% | 0.12 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA on / long only / 1 of 3 | 447.2% | 0.99 | n/a | n/a | n/a | 58.4% | 0.51 | n/a | 0.0% | -1.16 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA on / long only / 1 of 3 | 405.5% | 0.94 | n/a | n/a | n/a | 61.8% | 0.51 | n/a | 0.0% | -1.08 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA off / long only / 1 of 3 | 422.0% | 0.95 | n/a | n/a | n/a | 60.7% | 0.51 | n/a | 0.0% | -1.09 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA off / long only / 1 of 3 | 443.3% | 0.98 | n/a | n/a | n/a | 56.9% | 0.51 | n/a | 0.0% | -1.26 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA off / long+short / 1 of 3 | 444.9% | 1.60 | n/a | n/a | n/a | 31.9% | 0.50 | n/a | 24.8% | 0.13 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA off / long+short / 1 of 3 | 78.9% | 1.37 | n/a | n/a | n/a | 11.8% | 0.50 | n/a | 30.5% | 0.05 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA off / long only / 2 of 3 | 425.8% | 1.01 | n/a | n/a | n/a | 51.7% | 0.49 | n/a | 0.0% | -1.11 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA on / long only / 1 of 3 | 231.7% | 0.81 | n/a | n/a | n/a | 51.1% | 0.48 | n/a | 0.0% | -1.05 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA off / long only / 1 of 3 | 228.9% | 0.81 | n/a | n/a | n/a | 50.5% | 0.48 | n/a | 0.0% | -1.05 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA on / long only / 1 of 3 | 231.3% | 0.82 | n/a | n/a | n/a | 49.0% | 0.47 | n/a | 0.0% | -1.15 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 0.25 ATR / SMA on / long only / 2 of 3 | 318.5% | 0.93 | n/a | n/a | n/a | 48.3% | 0.47 | n/a | 0.0% | -1.09 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA off / long only / 1 of 3 | 230.1% | 0.82 | n/a | n/a | n/a | 48.1% | 0.47 | n/a | 0.0% | -1.19 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA off / long only / 2 of 3 | 285.4% | 0.92 | n/a | n/a | n/a | 44.4% | 0.47 | n/a | 0.0% | -1.06 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA on / long only / 2 of 3 | 192.6% | 0.82 | n/a | n/a | n/a | 40.9% | 0.46 | n/a | 0.0% | -1.16 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 1.00 ATR / SMA on / long only / 2 of 3 | 229.4% | 0.86 | n/a | n/a | n/a | 43.1% | 0.46 | n/a | 0.0% | -1.06 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA off / long+short / 1 of 3 | 111.9% | 1.46 | n/a | n/a | n/a | 13.9% | 0.46 | n/a | 29.8% | 0.06 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA off / long only / 2 of 3 | 188.0% | 0.81 | n/a | n/a | n/a | 39.4% | 0.45 | n/a | 0.0% | -1.29 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA on / long only / 1 of 3 | 156.1% | 0.73 | n/a | n/a | n/a | 42.5% | 0.45 | n/a | 0.0% | -1.04 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA off / long only / 1 of 3 | 157.3% | 0.73 | n/a | n/a | n/a | 42.4% | 0.45 | n/a | 0.0% | -1.03 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA on / long only / 2 of 3 | 156.4% | 0.77 | n/a | n/a | n/a | 39.1% | 0.45 | n/a | 0.0% | -1.04 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA off / long only / 1 of 3 | 157.4% | 0.74 | n/a | n/a | n/a | 40.0% | 0.45 | n/a | 0.0% | -1.03 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA off / long only / 1 of 3 | 168.2% | 0.75 | n/a | n/a | n/a | 42.5% | 0.45 | n/a | 0.0% | -1.23 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA on / long only / 1 of 3 | 157.6% | 0.74 | n/a | n/a | n/a | 39.7% | 0.45 | n/a | 0.0% | -1.03 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | wick / 2.00 ATR / SMA off / long only / 2 of 3 | 162.0% | 0.78 | n/a | n/a | n/a | 38.3% | 0.44 | n/a | 0.0% | -1.04 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA on / long only / 1 of 3 | 169.1% | 0.76 | n/a | n/a | n/a | 41.1% | 0.44 | n/a | 0.0% | -1.24 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA off / long only / 1 of 3 | 101.4% | 0.67 | n/a | n/a | n/a | 33.9% | 0.44 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA off / long only / 1 of 3 | 132.9% | 0.71 | n/a | n/a | n/a | 37.4% | 0.44 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA on / long only / 1 of 3 | 132.6% | 0.71 | n/a | n/a | n/a | 36.8% | 0.44 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA on / long only / 1 of 3 | 101.1% | 0.67 | n/a | n/a | n/a | 33.4% | 0.43 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA on / long only / 2 of 3 | 109.4% | 0.68 | n/a | n/a | n/a | 33.4% | 0.42 | n/a | 0.0% | -1.12 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA off / long only / 2 of 3 | 79.2% | 0.61 | n/a | n/a | n/a | 32.2% | 0.42 | n/a | 0.0% | -1.14 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA off / long only / 2 of 3 | 116.2% | 0.69 | n/a | n/a | n/a | 32.4% | 0.42 | n/a | 0.0% | -1.17 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA off / long only / 2 of 3 | 61.0% | 0.56 | n/a | n/a | n/a | 25.5% | 0.41 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 2.00 ATR / SMA on / long only / 2 of 3 | 60.7% | 0.56 | n/a | n/a | n/a | 25.7% | 0.40 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA off / long only / 2 of 3 | 83.1% | 0.62 | n/a | n/a | n/a | 27.7% | 0.40 | n/a | 0.0% | -1.03 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA on / long only / 2 of 3 | 86.0% | 0.63 | n/a | n/a | n/a | 28.7% | 0.40 | n/a | 0.0% | -1.03 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 1.00 ATR / SMA on / long only / 2 of 3 | 78.7% | 0.61 | n/a | n/a | n/a | 27.9% | 0.40 | n/a | 0.0% | -1.02 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA on / long only / 2 of 3 | 80.1% | 0.62 | n/a | n/a | n/a | 28.3% | 0.40 | n/a | 0.0% | -1.13 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA off / long only / 2 of 3 | 87.9% | 0.63 | n/a | n/a | n/a | 28.0% | 0.40 | n/a | 0.0% | -1.08 | Rejected | Closed-trade win rate 0.0%; not adopted. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA off / long+short / 2 of 3 | 113.7% | 1.13 | n/a | n/a | n/a | 8.3% | 0.22 | n/a | 22.2% | 0.14 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA off / long+short / 2 of 3 | 244.7% | 1.47 | n/a | n/a | n/a | 6.4% | 0.18 | n/a | 20.0% | 0.20 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | swing / 0.25 ATR / SMA off / long+short / 1 of 3 | 143.2% | 1.40 | n/a | n/a | n/a | 3.7% | 0.14 | n/a | 28.9% | 0.03 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 1.00 ATR / SMA off / long+short / 1 of 3 | n/a | -0.35 | n/a | n/a | n/a | 0.1% | 0.07 | n/a | 23.0% | 0.04 | Rejected | Did not replace the published stop. |
| 3 | 2026-11-19 | block / 0.25 ATR / SMA off / long+short / 1 of 3 | 289.4% | 1.38 | n/a | n/a | n/a | -3.5% | 0.03 | n/a | 20.6% | 0.02 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA on / long+short / 2 of 3 | 89.4% | 1.36 | n/a | n/a | n/a | -5.1% | 0.02 | n/a | 23.3% | 0.03 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA off / long+short / 2 of 3 | 71.8% | 1.12 | n/a | n/a | n/a | -14.1% | -0.12 | n/a | 23.8% | -0.02 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA on / long+short / 1 of 3 | 130.8% | 1.51 | n/a | n/a | n/a | n/a | -0.48 | n/a | 23.6% | 0.11 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
| 3 | 2026-11-19 | block / 2.00 ATR / SMA off / long+short / 1 of 3 | 105.2% | 1.21 | n/a | n/a | n/a | 72.3% | -0.69 | n/a | 24.6% | -2.43 | Rejected | Beat buy-and-hold Sharpe in-sample only. |
## Lessons

- A stop beyond the entry books a loss whenever it fills. Round 2 Binance BTC closed 27 in-sample trades at a 0.0% win rate because the winners never exited. Win rate on closed trades ignores those open marks.
- Of 710 round-2 baseline stop exits, 387 were wick-only: the bar's close finished back beyond the stop. A 0.25 ATR buffer is tight enough to turn wicks into losses.
- The opposite-signal exit is the only exit variant that beat equal-weight buy-and-hold Sharpe out of sample (0.92 vs 0.59). Trail and the combined rule beat Sortino in-sample only.
- The best cell of the 72-variant grid (swing, 2 ATR, SMA on, long and short, 1 of 3) had out-of-sample Sharpe 1.10 and return 24.5%. That Sharpe is the maximum of 72 and was not adopted. The published stop's out-of-sample return was 60.3%.
- Long-only closed trades in that grid won 0.0% of the time. The book then tracks the open longs.
- Size off realized cash. Do not size the next trade off unrealized profit.
- Cap gross notional. Risk divided by stop distance is leverage when the stop is tight. The uncapped shared book printed +2713.9% out of sample and an 85% drawdown; the 1x cap cut that to +548.5% and a 35.6% drawdown.
- A 10% open-risk cap does not by itself limit the drawdown if notional is uncapped or if open profit is given back.
- None of 1%, 2%, 3%, or 5% stayed inside a 25% out-of-sample max drawdown. Prefer the level whose reshuffle chance of a large drawdown stays tolerable. That was 1%.
- Turnover ranking by in-sample expectancy did not raise out-of-sample Sharpe at 1% (0.96 vs first-come 1.23).
- The gradient-boosting meta-label did not generalize. Out-of-sample Sharpe fell from 1.23 to 0.55, and the top probability bin predicted 36.8% wins against 24.3% realized.
- Buy-and-hold on this 20-series basket still drew down 72.6% out of sample, from 2024-12-09 to 2026-06-26. A strategy that beats its Sharpe can still have a deep drawdown.

## Live paper forward record

Started 2026-11-30 18:07 UTC. Opposite exit, 1% risk, 10,000 USDT, BTC, ETH, SOL, and ARB on Binance and KuCoin. Refresh this section with `python -m scripts.strategy_log_live --write` after a live paper run. Point it at `live_paper_runs.jsonl`, or pass `--mongo` to read the `live_paper_trades` collection.

<!-- LIVE_FORWARD_START -->
As of 2026-12-05 00:03 UTC.

| | |
| --- | --- |
| Closed trades | 6 |
| Win rate | 0.0% |
| Avg R | -1.078 |
| Realized P&L | -646.15 |
| Unrealized P&L | 4,294.82 |
| Equity | 13,648.67 |
| Max drawdown so far | n/a |
| Open positions | 8 |

ARB, BTC, ETH, and SOL shorts on Binance and KuCoin.

Max drawdown is n/a: this seed is one account snapshot, not an equity path.

| Symbol | Side | Exit | R |
| --- | --- | --- | --- |
| ETH | short | stop | -1.130 |
| ETH | short | stop | -1.130 |
| ARB | short | stop | -1.090 |
| ARB | short | stop | -1.080 |
| ARB | long | stop | -1.020 |
| ARB | long | stop | -1.020 |
<!-- LIVE_FORWARD_END -->
