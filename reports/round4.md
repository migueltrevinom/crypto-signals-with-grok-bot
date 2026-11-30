# Round 4

Published opposite exit, one shared 10,000 USDT book, one open trade per pair.
Portfolio open-risk cap is 10.0% of current equity.
The per-pair cap is that single trade, sized at the tested risk fraction.
Decision rule, fixed beforehand: highest first-come risk whose out-of-sample
max drawdown is at most 25.0%. Buy-and-hold is the equal-weight
daily book of the same 20 series. Monte Carlo permutes closed-trade R 1000 times and bets that risk sequentially. It is not the overlapping path.
Ruin means the shuffled equity falls to half of its start.

Recommended risk: 1% of equity per trade, because no tested risk stays inside a 25% drawdown; this is the lowest risk whose reshuffle probability of a 50% drawdown is under 50%.
At that risk, first-come out of sample return 2713.9%, CAGR 134.5%, Sharpe 1.30, Sortino 2.14, max drawdown 85.0%, longest drawdown 313 days, worst month -47.6%.
Buy and hold out of sample: return 86.4%, Sharpe 0.57, max drawdown 72.6%.
Turnover allocation helps out of sample at the recommended risk: no.
Meta-label helps out of sample: no.

## Variants tried

Evaluated in and out of sample: first-come and turnover at 1%, 2%, 3%, and 5% (8).
Meta-label thresholds inspected on in-sample out-of-fold scores only: 0.20, 0.25, 0.30, 0.40, 0.50, 0.60 (6).
Out-of-sample meta-label runs: 1, at the recommended risk.
The round-3 stop grid is not in this test. No other threshold was searched.

## First-come risk

| Risk | Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month | P(DD≥30%) | P(DD≥50%) | P(ruin) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1% | 2017-2022 | 3930963.6% | 616.4% | 2.08 | 3.63 | 72.8% | 195 | -39.2% | 88.0% | 3.8% | 0.1% |
| 1% recommended | 2023-now | 2713.9% | 134.5% | 1.30 | 2.14 | 85.0% | 313 | -47.6% | 99.9% | 34.0% | 1.2% |
| 2% | 2017-2022 | 6992026.1% | 697.5% | 2.05 | 3.55 | 72.2% | 245 | -46.0% | 100.0% | 69.7% | 1.5% |
| 2% | 2023-now | 3273.0% | 145.6% | 1.33 | 2.19 | 83.5% | 297 | -52.0% | 100.0% | 98.3% | 10.0% |
| 3% | 2017-2022 | 503912.1% | 388.8% | 1.77 | 2.95 | 80.2% | 601 | -46.1% | 100.0% | 99.6% | 9.2% |
| 3% | 2023-now | 5324.5% | 177.3% | 1.41 | 2.32 | 86.5% | 297 | -64.4% | 100.0% | 99.8% | 18.3% |
| 5% | 2017-2022 | 135733.8% | 283.0% | 1.59 | 2.75 | 86.3% | 342 | -44.1% | 100.0% | 100.0% | 21.9% |
| 5% | 2023-now | 2530.0% | 130.5% | 1.29 | 2.16 | 91.3% | 419 | -60.5% | 100.0% | 100.0% | 42.5% |

## Turnover allocation

| Risk | Sample | Return | CAGR | Sharpe | Sortino | Max DD | DD days | Worst month | P(DD≥30%) | P(DD≥50%) | P(ruin) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1% | 2017-2022 | 3357480.9% | 595.7% | 2.09 | 3.63 | 65.7% | 195 | -36.5% | 80.7% | 2.5% | 0.1% |
| 1% | 2023-now | 2428.3% | 128.2% | 1.27 | 2.09 | 80.2% | 297 | -41.3% | 99.7% | 25.9% | 0.9% |
| 2% | 2017-2022 | 1163937.4% | 471.2% | 1.87 | 3.19 | 78.6% | 247 | -43.9% | 100.0% | 82.3% | 4.1% |
| 2% | 2023-now | 5506.7% | 179.7% | 1.42 | 2.34 | 83.4% | 297 | -45.8% | 100.0% | 80.5% | 4.6% |
| 3% | 2017-2022 | 346356.6% | 355.9% | 1.75 | 2.87 | 72.9% | 480 | -52.4% | 100.0% | 98.9% | 10.2% |
| 3% | 2023-now | 2196.8% | 122.7% | 1.26 | 2.02 | 80.2% | 332 | -51.7% | 100.0% | 99.6% | 19.9% |
| 5% | 2017-2022 | 303.4% | 29.6% | 0.90 | 1.41 | 87.5% | 600 | -45.4% | 100.0% | 100.0% | 56.6% |
| 5% | 2023-now | 232.8% | 36.0% | 0.91 | 1.47 | 89.4% | 418 | -51.1% | 100.0% | 100.0% | 62.3% |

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
Filtered book at 1%, out of sample: return 865.0%, Sharpe 1.11, Sortino 1.79, max drawdown 82.5%, closed 1618.
Unfiltered first-come at the same risk: return 2713.9%, Sharpe 1.30, max drawdown 85.0%, closed 1826.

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

