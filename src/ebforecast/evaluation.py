"""Test-period forecasts and their scores."""

import json
import numpy as np
import pandas as pd
from scipy.stats import norm
from .config import DATA
from .config import NO_ACTUALS
from .config import TEST_END
from .config import TEST_START
from .config import SETTINGS
from .assemble import load_target
from .assemble import period
from .pipeline import MODELS
from .pipeline import final_quantiles
from .pipeline import clip
from .pipeline import to_frame
from .metrics import score
from .metrics import Z

ENERGYBENCH = DATA / "energybench"


def load_test(target, targets, weather, chosen):
    """(meta, baseline, quantiles per model) for the delivery days of the test period."""
    meta, base, preds = load_target(target, targets, weather)
    final = final_quantiles(target, preds, meta, chosen[target])
    keep = ((meta.day >= TEST_START) & (meta.day <= TEST_END)).to_numpy()
    qs = {**{m: clip(target, preds[m][keep]) for m in MODELS}, "FINAL": final[keep]}
    return meta[keep], base[keep], qs


def forecast_frame(target, meta, qs):
    return to_frame(target, qs["FINAL"], meta)


def has_energybench():
    return ENERGYBENCH.exists() and any(ENERGYBENCH.glob("*.json"))


def issue_date_of(delivery_day):
    """EnergyBench names each daily file by its issue date, one day before delivery."""
    return (pd.Timestamp(delivery_day) - pd.Timedelta(days=1)).date()


def _daily_files(target, meta):
    """Yield (row mask, target node, benchmark models) for each scored delivery day."""
    key = f"{SETTINGS['energybench']}_{target}"
    for d in meta.day.unique():
        delivery = str(pd.Timestamp(d).date())
        if delivery in NO_ACTUALS:
            continue
        path = ENERGYBENCH / f"{issue_date_of(d)}.json"
        js = json.loads(path.read_text())
        assert (
            js["delivery_date"] == delivery
        ), f"{path.name} is for {js['delivery_date']}, not {delivery}"
        node = js["series"][key]
        models = node.get("models") or js["models"]
        models = {
            name: entry.get(key, entry)
            for name, entry in models.items()
            if isinstance(entry, dict)
        }
        yield (meta.day == d).to_numpy(), node, models


def _array(values, length):
    """Float array with NaN for missing values; all NaN if the field is absent."""
    if not values or len(values) != length:
        return np.full(length, np.nan)
    return np.array([np.nan if v is None else v for v in values], float)


def energybench(target, meta):
    """(actual, baseline point, baseline sigma) aligned with meta, from the daily JSON files.

    Delivery days in NO_ACTUALS are not read and stay NaN, as does any missing actual value.
    """
    y, p, sig = (np.full(len(meta), np.nan) for _ in range(3))
    for m, node, models in _daily_files(target, meta):
        n = int(m.sum())
        actual = node.get("actual") or [None] * n
        assert len(actual) == n, f"{len(actual)} actuals, expected {n}"
        base = models["naive_weekly"]
        y[m] = _array(actual, n)
        p[m] = _array(base["p"], n)
        sig[m] = (_array(base["hi"], n) - _array(base["lo"], n)) / (2 * 1.2816)
    return y, p, sig


def benchmark_comparison(target, meta, q):
    """Compare our forecast with every benchmark model on exactly the quarter-hours both cover.

    Relative MAE and 10-90% coverage only, since the files give q10 and q90 but not all quantiles.
    """
    y, base_p, _ = energybench(target, meta)
    collected = {}
    for m, _, models in _daily_files(target, meta):
        n = int(m.sum())
        for name, entry in models.items():
            values = collected.setdefault(
                name, {k: np.full(len(meta), np.nan) for k in ("p", "lo", "hi")}
            )
            for k in values:
                values[k][m] = _array(entry.get(k), n)
    rows = []
    for name, values in collected.items():
        ok = (
            np.isfinite(y)
            & np.isfinite(base_p)
            & np.isfinite(values["p"])
            & np.isfinite(q[:, 4])
        )
        if not ok.any():
            continue
        base_error = np.abs(base_p[ok] - y[ok]).sum()
        band = ok & np.isfinite(values["lo"]) & np.isfinite(values["hi"])
        inside = (y[band] >= values["lo"][band]) & (y[band] <= values["hi"][band])
        rows.append(
            {
                "target": target,
                "model": name,
                "days": meta.day[ok].nunique(),
                "relMAE": np.abs(values["p"][ok] - y[ok]).sum() / base_error,
                "our_relMAE_same_points": np.abs(q[ok, 4] - y[ok]).sum() / base_error,
                "coverage80": inside.mean() if band.any() else np.nan,
            }
        )
    return rows


def evaluate_target(target, meta, base, qs):
    """Scores of every model plus Diebold-Mariano tests. Returns (rows, dm_rows, data for plots)."""
    scored = period(meta, TEST_START, TEST_END)  # drops the day without actuals
    meta = meta[scored]
    base = base[scored]
    qs = {k: v[scored] for k, v in qs.items()}
    local_y = meta.y.to_numpy()
    if has_energybench():
        y, bp, bs = energybench(target, meta)
    else:
        y = meta.y.to_numpy()
        bp = base.weekly.to_numpy()
        bs = base.sigma.to_numpy()
    qs = {
        "naive_weekly": bp[:, None] + bs[:, None] * Z,
        "naive_daily": np.repeat(base.daily.to_numpy()[:, None], 9, 1),
        **qs,
    }
    rows = []
    dm_rows = []
    for name, q in qs.items():
        r = score(y, q, bp, bs)
        if name == "naive_daily":
            r["relWIS"] = r["coverage80"] = np.nan
        rows.append(
            {
                "target": target,
                "model": name,
                "days": len(np.unique(meta.day[np.isfinite(y)])),
                **r,
            }
        )
    for other in [
        "naive_weekly",
        "ridge_hist",
        "ridge_wx",
    ]:  # negative DM = FINAL better
        d = pd.Series(
            np.abs(qs["FINAL"][:, 4] - y) - np.abs(qs[other][:, 4] - y),
            index=meta.index,
        )
        d = d.groupby(meta.day).mean().dropna().to_numpy()
        e = d - d.mean()
        n = len(d)
        var = (
            e @ e + 2 * sum((1 - k / 8) * (e[k:] @ e[:-k]) for k in range(1, 8))
        ) / n  # Newey-West
        stat = d.mean() / np.sqrt(var / n)
        dm_rows.append(
            {
                "target": target,
                "vs": other,
                "DM": stat,
                "p_value": 2 * norm.sf(abs(stat)),
            }
        )
    data = {"meta": meta, "y": y, "base_p": bp, "q": qs["FINAL"], "local_y": local_y}
    return rows, dm_rows, data
