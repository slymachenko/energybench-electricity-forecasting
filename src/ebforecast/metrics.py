import numpy as np
from scipy.stats import norm
from .config import QUANTILES

Z = norm.ppf(QUANTILES)


def pinball_wis(y, q):
    """WIS = 2 x mean pinball loss over q10..q90, per row."""
    d = y[:, None] - q
    tau = np.array(QUANTILES)
    return 2 * np.mean(np.maximum(tau * d, (tau - 1) * d), axis=1)


def score(y, q, base_p, base_sigma):
    base_q = base_p[:, None] + base_sigma[:, None] * Z
    ok = np.isfinite(y) & np.isfinite(base_q).all(1) & np.isfinite(q).all(1)
    y = y[ok]
    q = q[ok]
    base_p = base_p[ok]
    base_q = base_q[ok]
    ae = np.abs(q[:, 4] - y)
    return {
        "n": int(ok.sum()),
        "MAE": ae.mean(),
        "RMSE": np.sqrt(np.mean((q[:, 4] - y) ** 2)),
        "relMAE": ae.sum() / np.abs(base_p - y).sum(),
        "relWIS": pinball_wis(y, q).sum() / pinball_wis(y, base_q).sum(),
        "coverage80": np.mean((y >= q[:, 0]) & (y <= q[:, 8])),
    }
