"""Loading, time handling and the information cut-off."""

import numpy as np
import pandas as pd
from .config import DATA
from .config import TZ
from .config import ZONE

STEP = pd.Timedelta("15min")


def _read(pattern, required=True):
    files = sorted(DATA.glob(pattern))
    if not files:
        if required:
            raise FileNotFoundError(f"no file {pattern} in {DATA}")
        return None
    out = None
    for f in files:  # later files (sorted by name) take priority
        d = pd.read_csv(f)
        d.index = pd.to_datetime(d.pop("time_utc"), utc=True).rename("time_utc")
        out = d if out is None else d.combine_first(out)
    return out.sort_index()


def load_targets():
    d = _read(f"targets_{ZONE}_*.csv")
    return d.reindex(pd.date_range(d.index[0], d.index[-1], freq=STEP, name="time_utc"))


def load_weather():
    return _read(f"weather_{ZONE}_*.csv")


def load_fuels():
    """Gas and carbon daily closes, only if download_fuels.py was run."""
    return _read("fuels_*.csv", False)


def local_midnight(day):
    """UTC instant of 00:00 local time of a calendar day."""
    return pd.Timestamp(day).normalize().tz_localize(TZ).tz_convert("UTC")


def delivery_index(day):
    """The 96 (92 / 100 on clock-change days) quarter-hours of delivery day D."""
    end = local_midnight(pd.Timestamp(day) + pd.Timedelta(days=1))
    return pd.date_range(
        local_midnight(day), end, freq=STEP, inclusive="left", name="time_utc"
    )


def is_hourly(s):
    """True if the series only changes on the hour (BE wind and solar on ENTSO-E)."""
    recent = s.loc[:"2026-10-15"].dropna().iloc[-96 * 60 :]
    return bool((recent.groupby(recent.index.floor("h")).nunique() <= 1).mean() > 0.95)


def measurement_end(day, hourly):
    """Exclusive end of the measured data usable for delivery day D: 10:30 on D-1.
    An hourly mean is only usable once its whole hour is over."""
    cut = (
        (pd.Timestamp(day) - pd.Timedelta(days=1) + pd.Timedelta("10h30min"))
        .tz_localize(TZ)
        .tz_convert("UTC")
    )
    return cut.floor("h") if hourly else cut


def snapshot(targets, weather, issue_date):
    """Delete everything that was not public at 11:30 on the issue date."""
    d = pd.Timestamp(issue_date) + pd.Timedelta(days=1)  # delivery day
    t = targets[targets.index < local_midnight(d)].copy()  # prices: up to end of D-1
    for c in t.columns.drop("price"):
        t.loc[t.index >= measurement_end(d, is_hourly(targets[c])), c] = np.nan
    w = weather[
        weather.index <= local_midnight(d + pd.Timedelta(days=1)) + pd.Timedelta("1h")
    ].copy()
    return t, w
