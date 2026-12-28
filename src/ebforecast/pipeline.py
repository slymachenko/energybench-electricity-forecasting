"""Rolling-origin forecasting, ensembling, calibration and the baseline."""

import numpy as np
import pandas as pd
from .config import QCOLS
from .config import QUANTILES
from .config import RETRAIN_DAYS
from .config import TEST_END
from .config import TZ
from .config import VAL_START
from .data import STEP
from .data import delivery_index
from .data import is_hourly
from .data import local_midnight
from .data import measurement_end
from .features import build
from .models import Ridge24
from .models import GBM
from .models import naive

FIRST_TRAIN_DAY = "2024-03-25"
MODELS = ["ridge_hist", "ridge_wx", "gbm"]


def all_days(targets, weather):
    last = min(
        pd.Timestamp(TEST_END),
        weather.index[-1].tz_convert(TZ).tz_localize(None).normalize(),
    )
    return pd.date_range(FIRST_TRAIN_DAY, last, freq="D")


def folds(days):
    start = pd.Timestamp(VAL_START)
    while start <= days[-1]:
        yield start, min(start + pd.Timedelta(days=RETRAIN_DAYS - 1), days[-1])
        start += pd.Timedelta(days=RETRAIN_DAYS)


def make_model(name, hourly):
    if name == "gbm":
        return GBM(hourly)
    return Ridge24(use_weather=(name == "ridge_wx"))


def fit_predict(name, X, meta, first_day, last_day, hourly):
    """Train on delivery days <= first_day-2 (complete before the issue day), predict the block."""
    d = meta.day
    train = (d <= first_day - pd.Timedelta(days=2)).to_numpy()
    test = ((d >= first_day) & (d <= last_day)).to_numpy()
    model = make_model(name, hourly).fit(X[train], meta[train])
    return meta.index[test], model.predict(X[test], meta[test])


def baseline_frame(targets, target, days):
    """Naive forecasts and the EnergyBench baseline sigma (28 days up to the cut-off)."""
    s = targets[target]
    hourly = target != "price" and is_hourly(s)
    diff2 = (s - s.shift(672)) ** 2
    sig = np.sqrt(diff2.rolling(28 * 96 - 672, min_periods=672).mean())
    rows = []
    for day in days:
        idx = delivery_index(day)
        end = local_midnight(day) if target == "price" else measurement_end(day, hourly)
        sigma = sig.loc[: end - STEP].iloc[-1]
        rows.append(
            pd.DataFrame(
                {
                    "y": s.reindex(idx).to_numpy(float),
                    "day": day,
                    "weekly": s.reindex(idx - pd.Timedelta(days=7)).to_numpy(float),
                    "daily": naive(targets, target, idx, end, 1),
                    "sigma": sigma,
                },
                index=idx,
            )
        )
    return pd.concat(rows)


def calibrate(q, meta, window, mode="hour", shrink=0.7):
    """Shift each quantile so that, over the previous `window` delivery days with known actuals
    (<= D-2), it would have had the right coverage. One shift per quantile, either per local hour (mode="hour") or pooled ("all").
    """
    out = q.copy()
    hour = (
        meta.index.tz_convert(TZ).hour.to_numpy()
        if mode == "hour"
        else np.zeros(len(meta), int)
    )
    day = meta.day.to_numpy()
    y = meta.y.to_numpy()
    for d in np.unique(day):
        past = (
            (day <= d - np.timedelta64(2, "D"))
            & (day > d - np.timedelta64(window + 2, "D"))
            & np.isfinite(y)
            & np.isfinite(q).all(1)
        )
        now = day == d
        if len(np.unique(day[past])) < 14:
            continue
        for h in range(24):
            p = past & (hour == h)
            c = now & (hour == h)
            if not c.any() or not p.any():
                continue
            res = y[p, None] - q[p]
            shift = np.diag(
                np.quantile(res, QUANTILES, axis=0)
            )  # quantile i of residual i
            out[c] = (
                q[c] + shrink * shift
            )  # shrink < 1 applies only part of the correction
    return np.sort(out, axis=1)


def clip(target, q):
    return q if target == "price" else np.clip(q, 0, None)


def backtest_folds(
    target, X, meta, days, cache=None, only=None, budget=None, log=False
):
    """Base-model quantiles for every fold (or the fold starts in `only`), cached on disk."""
    import time

    t0 = time.time()
    hourly = target != "price" and bool(X.attrs["hourly"])
    preds = {m: np.full((len(meta), 9), np.nan) for m in MODELS}
    for first, last in folds(days):
        if only is not None and first not in only:
            continue
        for m in MODELS:
            f = cache / f"{target}_{m}_{first.date()}.npz" if cache else None
            if f and f.exists():
                z = np.load(f)
                idx = pd.to_datetime(z["t"], utc=True)
                q = z["q"]
            else:
                if budget and time.time() - t0 > budget:
                    return None
                idx, q = fit_predict(m, X, meta, first, last, hourly)
                if f:
                    np.savez_compressed(f, t=idx.as_unit("ns").asi8, q=q)
                if log:
                    print(
                        target, m, first.date(), f"{time.time() - t0:.0f}s", flush=True
                    )
            preds[m][meta.index.get_indexer(idx)] = q
    return preds


def final_quantiles(target, preds, meta, cfg):
    q = cfg["gbm_weight"] * preds["gbm"] + (1 - cfg["gbm_weight"]) * preds["ridge_wx"]
    if cfg["calibration_days"]:
        q = calibrate(
            q,
            meta,
            cfg["calibration_days"],
            cfg["calibration_mode"],
            cfg.get("calibration_shrink", 0.7),
        )
    return clip(target, np.sort(q, axis=1))


def to_frame(target, q, meta):
    """The deliverable layout. The point forecast is the median."""
    issue = (meta.day - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")
    f = pd.DataFrame(q, columns=QCOLS).round(3)
    f.insert(0, "point", f["q50"])
    f.insert(0, "time_utc", meta.index.strftime("%Y-%m-%dT%H:%M:%SZ"))
    f.insert(0, "target", target)
    f.insert(0, "issue_date", issue.to_numpy())
    return f
