# Round 4

Published opposite exit, one shared 10,000 USDT book, one open trade per pair.
Portfolio open-risk cap is 10.0% of current equity.
The per-pair cap is that single trade. Gross notional is capped at 1x realized
cash, so a tight stop cannot lever the book. Sizing uses realized cash,
not unrealized equity.
Decision rule, fixed beforehand: highest first-come risk whose out-of-sample
max drawdown is at most 25.0%. Buy-and-hold is the equal-weight
daily book of the same 20 series. Monte Carlo permutes closed-trade R 1000 times and bets that risk sequentially. It is not the overlapping path.
Ruin means the shuffled equity falls to half of its start.

Recommended risk: 1% of equity per trade, because no tested risk stays inside a 25% drawdown; this is the lowest risk whose reshuffle probability of a 50% drawdown is under 50%.
At that risk, first-come out of sample return 548.5%, CAGR 61.2%, Sharpe 1.23, Sortino 2.01, max drawdown 35.6%, longest drawdown 297 days, worst month -25.2%.
Buy and hold out of sample: return 86.4%, Sharpe 0.57, max drawdown 72.6% from 2024-12-09 to 2026-06-26.
Turnover allocation helps out of sample at the recommended risk: no.
Meta-label helps out of sample: no.

## Variants tried

Evaluated in and out of sample: first-come and turnover at 1%, 2%, 3%, and 5% (8).
Meta-label thresholds inspected on in-sample out-of-fold scores only: 0.20, 0.25, 0.30, 0.40, 0.50, 0.60 (6).
Out-of-sample meta-label runs: 1, at the recommended risk.
The round-3 stop grid is not in this test. No other threshold was searched.

## What the first pass got wrong

Round 3's +60.3% out of sample was the equal-weight of twenty separate
10,000 books. A gain in one pair did not resize the others. The first
round-4 pass put all twenty series in one book and set notional to
risk_cash / stop_distance with no spot cap, then sized the next trade off
marked equity including open profit. A 1% risk and a 0.5% stop is 2x
notional on that trade, and several open trades stacked. That leverage,
compounded on unrealized gains, is the jump from +60.3% to +2713.9%.
The 85% drawdown and the −47.6% month were give-backs of that leveraged
open profit, not fifty stopped-out R on a 10% risk budget. Stop fills
were at the stop price, fees were once per side, and closed PnL was not
added twice. The missing constraint was the notional cap.
This pass caps gross notional at 1x realized cash, refuses a new trade
when open risk would exceed 10% of that cash, and fills a stop at the
bar's open when the bar gaps through it. Fees and 5 bps of slippage are
still charged once per side.

## First-come risk

| Risk | Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month | P(DD≥30%) | P(DD≥50%) | P(ruin) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1% | 2017-2022 | 28843.0% | 187.2% | 1.92 | 3.33 | 32.9% | 245 | -20.1% | 80.2% | 3.1% | 0.1% |
| 1% recommended | 2023-now | 548.5% | 61.2% | 1.23 | 2.01 | 35.6% | 297 | -25.2% | 95.1% | 12.7% | 0.8% |
| 2% | 2017-2022 | 17198.4% | 161.0% | 1.68 | 2.91 | 33.9% | 248 | -18.6% | 100.0% | 83.0% | 4.1% |
| 2% | 2023-now | 485.0% | 57.0% | 1.10 | 1.78 | 40.7% | 297 | -28.5% | 100.0% | 97.0% | 17.4% |
| 3% | 2017-2022 | 7232.0% | 122.4% | 1.45 | 2.42 | 56.5% | 586 | -23.1% | 100.0% | 99.9% | 11.2% |
| 3% | 2023-now | 1116.7% | 89.3% | 1.32 | 2.16 | 50.6% | 348 | -31.8% | 100.0% | 99.5% | 17.6% |
| 5% | 2017-2022 | 15378.2% | 155.6% | 1.56 | 2.62 | 48.6% | 311 | -25.8% | 100.0% | 100.0% | 17.3% |
| 5% | 2023-now | 125.5% | 23.1% | 0.64 | 0.99 | 77.8% | 723 | -32.8% | 100.0% | 100.0% | 80.5% |

## Turnover allocation

| Risk | Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month | P(DD≥30%) | P(DD≥50%) | P(ruin) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1% | 2017-2022 | 24306.4% | 178.2% | 1.85 | 3.18 | 35.1% | 248 | -17.5% | 53.4% | 0.9% | 0.0% |
| 1% | 2023-now | 310.3% | 43.4% | 0.96 | 1.54 | 40.6% | 297 | -22.7% | 96.9% | 16.5% | 0.7% |
| 2% | 2017-2022 | 5715.6% | 113.0% | 1.43 | 2.30 | 49.2% | 299 | -24.0% | 100.0% | 73.6% | 3.4% |
| 2% | 2023-now | 328.4% | 45.0% | 0.95 | 1.53 | 44.8% | 373 | -23.2% | 100.0% | 97.5% | 24.7% |
| 3% | 2017-2022 | 9450.5% | 133.6% | 1.47 | 2.43 | 55.1% | 333 | -22.9% | 100.0% | 94.3% | 7.9% |
| 3% | 2023-now | 97.3% | 18.9% | 0.59 | 0.91 | 56.6% | 987 | -25.9% | 100.0% | 100.0% | 41.1% |
| 5% | 2017-2022 | 3444.1% | 94.3% | 1.17 | 2.00 | 68.7% | 642 | -36.7% | 100.0% | 100.0% | 21.7% |
| 5% | 2023-now | 304.3% | 42.9% | 0.88 | 1.40 | 66.3% | 958 | -35.6% | 100.0% | 100.0% | 36.1% |

## Buy and hold

| Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2017-2022 | 2195.3% | 79.2% | 1.11 | 1.58 | 86.8% | 1086 | -38.4% |
| 2023-now | 86.4% | 17.3% | 0.57 | 0.83 | 72.6% | 721 | -30.7% |

## Meta-label

Gradient boosting, depth 2, 80 trees, learning rate 0.05, subsample 0.8. Trained on 2362 in-sample closed trades. Walk-forward purged CV, 5 entry-time blocks, 10-day embargo. Features: vol_percentile, sma_distance, tfc_code, confluence, mode_length, block_atr, block_missing, btc_up, log_hours_since, volume_z.

| Threshold | Kept | OOF mean R | Eligible |
| --- | --- | --- | --- |
| 0.20 | 1327 | 1.08 | yes |
| 0.25 | 797 | 0.83 | yes |
| 0.30 | 386 | 0.37 | no |
| 0.40 | 85 | 0.49 | no |
| 0.50 | 21 | 0.30 | no |
| 0.60 | 6 | -0.80 | no |

Threshold used out of sample: 0.20.
Filtered book at 1%, out of sample: return 77.7%, Sharpe 0.55, Sortino 0.83, max drawdown 41.0%, closed 961.
Unfiltered first-come at the same risk: return 548.5%, Sharpe 1.23, max drawdown 35.6%, closed 1040.

### Calibration (out of fold)

Brier score 0.17.

| Bin | n | Predicted | Realized |
| --- | --- | --- | --- |
|  | 378 | 14.9% | 18.5% |
|  | 378 | 19.9% | 18.3% |
|  | 378 | 23.6% | 22.0% |
|  | 378 | 27.7% | 25.4% |
|  | 378 | 36.8% | 24.3% |

### Feature importance

- vol_percentile: 0.233
- volume_z: 0.191
- sma_distance: 0.167
- log_hours_since: 0.160
- block_atr: 0.159
- mode_length: 0.040
- btc_up: 0.034
- tfc_code: 0.010
- confluence: 0.006
- block_missing: 0.000

## Equity curve

![Out-of-sample equity](round4_equity.png)

Out of sample, growth of 1. Buy and hold, first-come at the recommended
risk, and turnover at that same risk.

