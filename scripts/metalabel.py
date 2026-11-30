"""In-sample meta-label. Predicts whether a published opposite trade wins.

Features use only information known at the signal close. The classifier is a
fixed sklearn gradient-boosting model. Thresholds are chosen on walk-forward
out-of-fold scores, then one chosen threshold is applied out of sample.
"""

from datetime import datetime, timedelta

import numpy as np
from sklearn.ensemble import GradientBoostingClassifier

FEATURE_NAMES = (
    "vol_percentile",
    "sma_distance",
    "tfc_code",
    "confluence",
    "mode_length",
    "block_atr",
    "block_missing",
    "btc_up",
    "log_hours_since",
    "volume_z",
)
TFC_CODE = {"4h": 0, "6h": 1, "8h": 2, "1d": 3, "3d": 4, "1w": 5, "1M": 6}
THRESHOLDS = (0.20, 0.25, 0.30, 0.40, 0.50, 0.60)
MIN_KEEP = 0.25
EMBARGO_DAYS = 10
N_SPLITS = 5


def _sma(values: list[float], length: int) -> list[float | None]:
    out: list[float | None] = [None] * len(values)
    if len(values) < length:
        return out
    total = sum(values[:length])
    out[length - 1] = total / length
    for index in range(length, len(values)):
        total += values[index] - values[index - length]
        out[index] = total / length
    return out


def _last_index(times: list[datetime], when: datetime) -> int:
    lo, hi = 0, len(times)
    while lo < hi:
        mid = (lo + hi) // 2
        if times[mid] <= when:
            lo = mid + 1
        else:
            hi = mid
    return lo - 1


def _daily_range(bars: list) -> tuple[list[datetime], list[float]]:
    times = [bar.close_time for bar in bars]
    ranges = []
    previous = bars[0].close if bars else 0.0
    for index, bar in enumerate(bars):
        if index == 0:
            true_range = bar.high - bar.low
        else:
            true_range = max(bar.high - bar.low, abs(bar.high - previous), abs(bar.low - previous))
        previous = bar.close
        ranges.append(true_range / bar.close if bar.close else 0.0)
    return times, ranges


def _percentile(history: list[float], value: float) -> float:
    if len(history) < 30:
        return 0.5
    window = history[-252:]
    return sum(item <= value for item in window) / len(window)


def build_feature_table(entries: list, series: dict, btc_daily: list) -> dict[str, list[float]]:
    """One feature row per signal. `series` is that signal's own pair."""
    daily = series.get("1d", [])
    day_times, day_range = _daily_range(daily) if daily else ([], [])
    btc_times = [bar.close_time for bar in btc_daily]
    btc_sma = _sma([bar.close for bar in btc_daily], 200)
    by_tf: dict[str, tuple[list[datetime], list]] = {}
    for timeframe, bars in series.items():
        by_tf[timeframe] = ([bar.close_time for bar in bars], bars)
    ordered = sorted(entries, key=lambda item: item.close_time)
    previous: datetime | None = None
    rows: dict[str, list[float]] = {}
    for entry in ordered:
        day_index = _last_index(day_times, entry.close_time) if day_times else -1
        if day_index >= 0:
            vol_pct = _percentile(day_range[:day_index], day_range[day_index])
        else:
            vol_pct = 0.5
        sma = float(entry.inputs.get("sma_6h") or 0.0)
        atr = entry.atr if entry.atr else 0.0
        if atr > 0:
            signed = (entry.price - sma) / atr
            sma_distance = signed if entry.direction == "long" else -signed
        else:
            sma_distance = 0.0
        block = entry.inputs.get("block")
        if block is None or atr <= 0:
            block_atr = 0.0
            block_missing = 1.0
        else:
            block_atr = abs(entry.price - float(block)) / atr
            block_missing = 0.0
        btc_index = _last_index(btc_times, entry.close_time) if btc_times else -1
        btc_up = 0.0
        if btc_index >= 0 and btc_sma[btc_index] is not None:
            btc_up = 1.0 if btc_daily[btc_index].close > btc_sma[btc_index] else 0.0
        if previous is None:
            hours = 24 * 30
        else:
            hours = max((entry.close_time - previous).total_seconds() / 3600, 0.0)
        previous = entry.close_time
        volume_z = 0.0
        times, bars = by_tf.get(entry.timeframe, ([], []))
        bar_index = _last_index(times, entry.close_time) if times else -1
        if bar_index >= 20:
            window = [bars[index].volume for index in range(bar_index - 20, bar_index)]
            mean = sum(window) / len(window)
            var = sum((item - mean) ** 2 for item in window) / len(window)
            std = var**0.5
            if std > 0:
                volume_z = (bars[bar_index].volume - mean) / std
        rows[entry.signal_id] = [
            vol_pct,
            sma_distance,
            float(TFC_CODE.get(str(entry.inputs.get("tfc") or ""), -1)),
            float(len(entry.inputs.get("decision_tfs") or [])),
            float(entry.inputs.get("mode_length") or 0),
            block_atr,
            block_missing,
            btc_up,
            float(np.log1p(hours)),
            volume_z,
        ]
    return rows


def walk_forward_splits(
    opened: list[datetime],
    closed: list[datetime | None],
    *,
    n_splits: int = N_SPLITS,
    embargo_days: int = EMBARGO_DAYS,
) -> list[tuple[list[int], list[int]]]:
    """Train on trades closed before each later test block, minus the embargo."""
    order = sorted(range(len(opened)), key=lambda index: opened[index])
    if len(order) < n_splits * 2:
        return []
    size = len(order) // n_splits
    folds = [order[index * size : (index + 1) * size] for index in range(n_splits - 1)]
    folds.append(order[(n_splits - 1) * size :])
    splits = []
    for fold in folds[1:]:
        test_start = min(opened[index] for index in fold)
        cutoff = test_start - timedelta(days=embargo_days)
        test_set = set(fold)
        train = [
            index
            for index in range(len(opened))
            if index not in test_set
            and closed[index] is not None
            and closed[index] <= cutoff
        ]
        if train and fold:
            splits.append((train, list(fold)))
    return splits


def _model() -> GradientBoostingClassifier:
    return GradientBoostingClassifier(
        n_estimators=80,
        max_depth=2,
        learning_rate=0.05,
        subsample=0.8,
        random_state=7,
    )


def out_of_fold(
    features: np.ndarray,
    labels: np.ndarray,
    opened: list[datetime],
    closed: list[datetime | None],
) -> np.ndarray:
    scores = np.full(len(labels), np.nan)
    for train, test in walk_forward_splits(opened, closed):
        y_train = labels[train]
        if len(set(y_train.tolist())) < 2:
            scores[test] = float(y_train.mean()) if len(y_train) else 0.0
            continue
        model = _model()
        model.fit(features[train], y_train)
        scores[test] = model.predict_proba(features[test])[:, 1]
    return scores


def choose_threshold(
    scores: np.ndarray, r_multiples: np.ndarray
) -> tuple[float | None, list[dict]]:
    """Highest out-of-fold mean R that still keeps at least 25% of labeled trades."""
    usable = ~np.isnan(scores)
    base_n = int(usable.sum())
    rows = []
    best: tuple[float, float] | None = None
    for threshold in THRESHOLDS:
        kept = usable & (scores >= threshold)
        count = int(kept.sum())
        mean_r = float(r_multiples[kept].mean()) if count else None
        eligible = count >= max(30, int(MIN_KEEP * base_n))
        rows.append(
            {"threshold": threshold, "kept": count, "mean_r": mean_r, "eligible": eligible}
        )
        if eligible and mean_r is not None and (best is None or mean_r > best[0]):
            best = (mean_r, threshold)
    return (None if best is None else best[1]), rows


def fit_model(features: np.ndarray, labels: np.ndarray) -> GradientBoostingClassifier:
    model = _model()
    model.fit(features, labels)
    return model


def calibration(scores: np.ndarray, labels: np.ndarray, bins: int = 5) -> dict:
    usable = ~np.isnan(scores)
    pred = scores[usable]
    actual = labels[usable]
    if len(pred) < bins:
        return {"brier": None, "bins": []}
    order = np.argsort(pred)
    pred = pred[order]
    actual = actual[order]
    chunks = np.array_split(np.arange(len(pred)), bins)
    table = []
    for chunk in chunks:
        if len(chunk) == 0:
            continue
        table.append(
            {
                "n": int(len(chunk)),
                "predicted": float(pred[chunk].mean()),
                "realized": float(actual[chunk].mean()),
            }
        )
    brier = float(np.mean((pred - actual) ** 2))
    return {"brier": brier, "bins": table}


def importances(model: GradientBoostingClassifier) -> list[tuple[str, float]]:
    pairs = list(zip(FEATURE_NAMES, model.feature_importances_, strict=True))
    return sorted(pairs, key=lambda item: item[1], reverse=True)
