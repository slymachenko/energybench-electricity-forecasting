"""Run with: python tests/test_leakage.py (also works under pytest)."""

import numpy as np
import pandas as pd
from ebforecast.config import TARGETS
from ebforecast.data import delivery_index
from ebforecast.data import load_targets
from ebforecast.data import load_weather
from ebforecast.data import measurement_end
from ebforecast.data import snapshot
from ebforecast.features import build

ISSUE = [
    "2026-03-28",
    "2026-10-16",
    "2026-10-24",
    "2026-11-13",
]  # includes clock changes


def test_cutoff_times():
    assert measurement_end("2026-10-17", False) == pd.Timestamp(
        "2026-10-16 08:30", tz="UTC"
    )
    assert measurement_end("2026-10-17", True) == pd.Timestamp(
        "2026-10-16 08:00", tz="UTC"
    )
    assert measurement_end("2026-11-17", False) == pd.Timestamp(
        "2026-11-16 09:30", tz="UTC"
    )


def test_clock_change_lengths():
    assert len(delivery_index("2026-03-29")) == 92
    assert len(delivery_index("2026-10-25")) == 100


def test_future_data_does_not_change_features():
    targets = load_targets()
    weather = load_weather()
    for issue in ISSUE:
        day = pd.Timestamp(issue) + pd.Timedelta(days=1)
        t, w = snapshot(targets, weather, issue)
        days = pd.date_range("2026-01-01", day)
        for target in TARGETS:
            a, ma = build(target, targets, weather, days)
            b, mb = build(target, t, w, days)
            m = (ma.day == day).to_numpy()
            np.testing.assert_allclose(
                a[m], b[m], rtol=1e-5, atol=1e-4, err_msg=f"{target} {issue}"
            )
            np.testing.assert_allclose(ma.anchor[m], mb.anchor[m], rtol=1e-6)
            np.testing.assert_allclose(ma.scale[m], mb.scale[m], rtol=1e-6)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("passed", name)
