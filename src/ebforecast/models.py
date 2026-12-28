"""Models. All work on the transformed target and return (n_rows, 9) quantiles in original units."""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from .config import QUANTILES


def _transform(meta):
    return (meta.y - meta.anchor) / meta.scale


def _back(pred, meta):
    return pred * meta.scale.to_numpy()[:, None] + meta.anchor.to_numpy()[:, None]


class Ridge24:
    """One ridge regression per local hour; quantiles from recent in-sample residuals.
    use_weather=False gives the history-only statistical baseline."""

    def __init__(self, use_weather=True, alpha=30.0):
        self.use_weather = use_weather
        self.alpha = alpha

    def _cols(self, X):
        base = [
            c
            for c in X.columns
            if "." not in c and c not in ("hour", "minute", "trend")
        ]
        if not self.use_weather:
            return base
        keep = [
            c
            for c in X.columns
            if "." in c
            and not any(
                m in c
                for m in (
                    ".icon_eu",
                    ".gfs_",
                    ".ecmwf_",
                    "dirsin",
                    "dircos",
                    "direct_normal",
                    "diffuse",
                    "_10m",
                )
            )
        ]
        return base + keep

    def fit(self, X, meta):
        y = _transform(meta)
        ok = np.isfinite(y.to_numpy())
        X = X[ok]
        y = y[ok].to_numpy()
        self.cols = self._cols(X)
        A = X[self.cols]
        self.med = A.median().fillna(0)
        A = A.fillna(self.med)
        self.mu = A.mean()
        self.sd = A.std().replace(0, 1).fillna(1)
        A = ((A - self.mu) / self.sd).clip(-8, 8).to_numpy()
        self.models = {}
        for h in range(24):
            m = (X["hour"] == h).to_numpy()
            model = Ridge(alpha=self.alpha).fit(A[m], y[m])
            res = (y[m] - model.predict(A[m]))[-120 * 4 :]
            self.models[h] = (model, np.quantile(res, QUANTILES))
        return self

    def predict(self, X, meta):
        A = ((X[self.cols].fillna(self.med) - self.mu) / self.sd).clip(-8, 8).to_numpy()
        out = np.full((len(X), 9), np.nan)
        for h, (model, rq) in self.models.items():
            m = (X["hour"] == h).to_numpy()
            if m.any():
                out[m] = model.predict(A[m])[:, None] + rq
        return _back(out, meta)


class GBM:
    """Gradient boosting with pinball loss, one model per quantile."""

    def __init__(self, hourly, max_iter=250, leaves=31, lr=0.05, min_leaf=80):
        self.hourly = hourly
        self.kw = dict(
            loss="quantile",
            max_iter=max_iter,
            max_leaf_nodes=leaves,
            learning_rate=lr,
            min_samples_leaf=min_leaf,
            l2_regularization=1.0,
            max_features=0.5,
            early_stopping=False,
            random_state=0,
        )

    def fit(self, X, meta):
        y = _transform(meta)
        ok = np.isfinite(y.to_numpy())
        # thin the rows: one per hour for hourly targets, every second quarter-hour otherwise
        minute = X["minute"].to_numpy().astype(int)
        if self.hourly:
            ok &= minute % 60 == 0
        else:
            ok &= ((minute // 15) % 2) == (np.arange(len(X)) // 96 % 2)
        self.models = [
            HistGradientBoostingRegressor(quantile=q, **self.kw).fit(X[ok], y[ok])
            for q in QUANTILES
        ]
        return self

    def predict(self, X, meta):
        out = np.column_stack([m.predict(X) for m in self.models])
        return _back(np.sort(out, axis=1), meta)


def naive(targets, target, idx, ends, days_back):
    """Value `days_back` days earlier; if that was not yet measured, go one day further back."""
    s = targets[target]
    out = np.full(len(idx), np.nan)
    for k in range(days_back, days_back + 3):
        t = idx - pd.Timedelta(days=k)
        v = s.reindex(t).to_numpy(float).copy()
        v[np.asarray(t >= ends)] = np.nan
        out = np.where(np.isnan(out), v, out)
    return out
