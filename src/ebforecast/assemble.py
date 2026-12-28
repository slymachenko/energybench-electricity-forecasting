"""Collect the cached base forecasts."""

import pandas as pd
from .config import NO_ACTUALS
from .config import RESULTS
from .config import VAL_START
from .features import build
from .pipeline import all_days
from .pipeline import backtest_folds
from .pipeline import baseline_frame


def load_target(target, targets, weather):
    days = all_days(targets, weather)
    X, meta = build(target, targets, weather, days)
    preds = backtest_folds(target, X, meta, days, RESULTS / "cache")
    keep = (meta.day >= VAL_START).to_numpy()
    meta = meta[keep]
    preds = {k: v[keep] for k, v in preds.items()}
    base = baseline_frame(targets, target, pd.DatetimeIndex(meta.day.unique()))
    return meta, base, preds


def period(meta, start, end):
    return (
        (meta.day >= start)
        & (meta.day <= end)
        & ~meta.day.isin(pd.to_datetime(NO_ACTUALS))
    ).to_numpy()
