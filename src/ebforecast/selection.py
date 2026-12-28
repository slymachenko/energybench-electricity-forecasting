"""Choice of ensemble weight and calibration, on validation days only."""
import numpy as np
import pandas as pd
from .config import VAL_END
from .assemble import load_target
from .assemble import period
from .pipeline import MODELS
from .pipeline import final_quantiles
from .pipeline import clip
from .metrics import score
from .metrics import Z

WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]
# (window in days, grouping, share of the correction applied)
CALIBRATIONS = [(0, "all", 0.7)] + [(n, m, s) for n in (28, 56, 112) for m in ("hour", "all") for s in (0.7, 1.0)]


def select(target, targets, weather):
    """Return (chosen config, table of model scores, table of all grid points)."""
    meta, base, preds = load_target(target, targets, weather)
    keep = (meta.day <= VAL_END).to_numpy()      # nothing after validation is used
    meta = meta[keep]
    base = base[keep]
    preds = {k: v[keep] for k, v in preds.items()}
    val = period(meta, "2026-01-29", VAL_END)    # first block is calibration warm-up
    y = meta.y.to_numpy()[val]
    bp = base.weekly.to_numpy()[val]
    bs = base.sigma.to_numpy()[val]

    def evaluate(q):
        return score(y, clip(target, q)[val], bp, bs)

    rows = [{"target": target, "model": "naive_weekly",
             **evaluate(base.weekly.to_numpy()[:, None] + base.sigma.to_numpy()[:, None] * Z)}]
    daily = evaluate(np.repeat(base.daily.to_numpy()[:, None], 9, 1))
    rows.append({"target": target, "model": "naive_daily", **daily, "relWIS": np.nan, "coverage80": np.nan})
    rows += [{"target": target, "model": m, **evaluate(preds[m])} for m in MODELS]
    grid = []
    for w in WEIGHTS:
        for window, mode, shrink in CALIBRATIONS:
            cfg = {"gbm_weight": w, "calibration_days": window, "calibration_mode": mode,
                   "calibration_shrink": shrink}
            grid.append({**cfg, **evaluate(final_quantiles(target, preds, meta, cfg))})
    grid = pd.DataFrame(grid)
    best = grid.loc[(grid.relMAE + grid.relWIS).idxmin()]
    chosen = {"gbm_weight": float(best.gbm_weight), "calibration_days": int(best.calibration_days),
              "calibration_mode": str(best.calibration_mode),
              "calibration_shrink": float(best.calibration_shrink)}
    rows.append({"target": target, "model": "FINAL", **best[["n", "MAE", "RMSE", "relMAE", "relWIS", "coverage80"]]})
    return chosen, pd.DataFrame(rows), grid
