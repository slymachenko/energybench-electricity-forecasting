"""Feature matrix. Every row for delivery day D uses only information public at 11:30 on D-1."""

import warnings
import numpy as np
import pandas as pd
from .config import SETTINGS
from .config import TZ
from .data import STEP
from .data import delivery_index
from .data import local_midnight
from .data import measurement_end
from .data import is_hourly

H = pd.Timedelta("1h")
DAY = pd.Timedelta("1D")


def holidays(years):
    """Public holidays of the configured zone for each of the given years.

    Some fall on a fixed date. The others move with Easter Sunday, which is computed
    with the Meeus/Jones/Butcher algorithm for the Gregorian calendar.
    """
    out = []
    for year in years:
        # position of the year in the 19-year Metonic cycle, after which moon phases repeat
        golden = year % 19
        century = year // 100
        year_of_century = year % 100
        # leap-year rule: centuries are leap years only if divisible by 4
        leap_centuries = century // 4
        century_rest = century % 4
        # correction for the slow drift of the lunar cycle
        lunar_correction = (8 * century + 13) // 25
        # days from 21 March to the spring ("paschal") full moon
        to_full_moon = (
            19 * golden + century - leap_centuries - lunar_correction + 15
        ) % 30
        leap_years = year_of_century // 4
        year_rest = year_of_century % 4
        # days from that full moon to the following Sunday, minus one
        to_sunday = (
            32 + 2 * century_rest + 2 * leap_years - to_full_moon - year_rest
        ) % 7
        # rare exception that moves Easter one week earlier
        late_shift = (golden + 11 * to_full_moon + 22 * to_sunday) // 451
        # turn the day count into a calendar month (3 or 4) and day
        month, day_before = divmod(to_full_moon + to_sunday - 7 * late_shift + 114, 31)
        easter = pd.Timestamp(year, month, day_before + 1)

        # moving holidays such as Easter Monday (+1 day) or Ascension Day (+39)
        out += [
            easter + pd.Timedelta(days=offset) for offset in SETTINGS["easter_offsets"]
        ]
        out += [
            pd.Timestamp(year, month, day) for month, day in SETTINGS["fixed_holidays"]
        ]
    return pd.DatetimeIndex(out)


def calendar(idx):
    loc = idx.tz_convert(TZ)
    date = loc.tz_localize(None).normalize()
    hol = holidays(range(date.year.min() - 1, date.year.max() + 2))
    minute = loc.hour * 60 + loc.minute
    doy = loc.day_of_year.to_numpy() * 2 * np.pi / 365.25
    return pd.DataFrame(
        {
            "minute": minute,
            "dow": loc.day_of_week,
            "hour": loc.hour,
            "weekend": (loc.day_of_week >= 5).astype(int),
            "holiday": date.isin(hol).astype(int),
            "bridge": (
                ((loc.day_of_week == 0) & (date + DAY).isin(hol))
                | ((loc.day_of_week == 4) & (date - DAY).isin(hol))
            ).astype(int),
            "doy_sin": np.sin(doy),
            "doy_cos": np.cos(doy),
            "trend": (date - pd.Timestamp("2024-03-01")).days,
        },
        index=idx,
    )


def weather_features(weather, idx, hourly):
    """Interpolate hourly 2-day-ahead forecasts to the target rows.
    Open-Meteo radiation is the mean over the preceding hour, so it is centred 30 min earlier.
    """
    centre = (
        idx.floor("h") + pd.Timedelta("30min")
        if hourly
        else idx + pd.Timedelta("7min30s")
    )

    def interp(s, times, shift=pd.Timedelta(0)):
        s = s.dropna()
        if s.empty:
            return np.full(len(times), np.nan)
        x = (s.index + shift).as_unit("ns").asi8
        t = times.as_unit("ns").asi8
        v = np.interp(t, x, s.to_numpy(float), left=np.nan, right=np.nan)
        # do not bridge holes longer than 6 hours
        pos = np.clip(np.searchsorted(x, t), 1, len(x) - 1)
        v[(x[pos] - x[pos - 1]) > 6 * 3600 * 1e9] = np.nan
        return v

    warnings.filterwarnings("ignore", "Mean of empty slice")
    warnings.filterwarnings("ignore", "All-NaN")
    groups = {}
    for col in weather.columns:
        point, model, var = col.split(".")
        groups.setdefault((point, var), []).append((model, col))
    out = {}
    for (point, var), cols in groups.items():
        if var == "wind_direction_100m":
            for fn, name in [(np.sin, "dirsin"), (np.cos, "dircos")]:
                out[f"{point}.{name}"] = np.nanmean(
                    [interp(fn(np.deg2rad(weather[c])), centre) for _, c in cols],
                    axis=0,
                )
            continue
        shift = (
            -pd.Timedelta("30min")
            if ("radiation" in var or "irradiance" in var)
            else pd.Timedelta(0)
        )
        vals = np.array([interp(weather[c], centre, shift) for _, c in cols])
        out[f"{point}.{var}"] = np.nanmean(vals, axis=0)
        if var in ("wind_speed_100m", "shortwave_radiation"):
            out[f"{point}.{var}.spread"] = np.nanmax(vals, axis=0) - np.nanmin(
                vals, axis=0
            )
            for (model, _), v in zip(cols, vals):
                out[f"{point}.{var}.{model}"] = v
        if var == "wind_speed_100m":
            # turbine power-curve proxy, averaged over the weather models
            p = np.clip((vals**3 - 3.0**3) / (12.0**3 - 3.0**3), 0, 1)
            p = np.where(np.isnan(vals), np.nan, np.where(vals > 25, 0, p))
            out[f"{point}.windpower"] = np.nanmean(p, axis=0)
        if var == "temperature_2m":
            smooth = pd.concat([weather[c] for _, c in cols], axis=1).mean(axis=1)
            out[f"{point}.temp_24h"] = interp(
                smooth.rolling(24, min_periods=12).mean(), centre
            )
    return pd.DataFrame(out, index=idx)


def select_weather(target, weather):
    """Locations and variables each target sees. Columns are point.model.variable."""
    columns = {}
    for column in weather.columns:
        point, model, variable = column.split(".")
        columns.setdefault((point, variable), {})[model] = column

    recipe = SETTINGS["weather"][target]
    needed = {point for _, points, _ in recipe for point in points}
    missing = needed - {point for point, _ in columns}
    if missing:
        raise ValueError(
            f"weather file lacks the points {sorted(missing)}; see the README download command"
        )

    out = {}
    for name, points, variables in recipe:
        for variable in variables:
            by_model = {}
            for point in points:
                for model, column in columns.get((point, variable), {}).items():
                    by_model.setdefault(model, []).append(column)
            for model, members in by_model.items():
                out[f"{name}.{model}.{variable}"] = weather[members].mean(axis=1)
    return pd.DataFrame(out, index=weather.index)


def build(target, targets, weather, days, fuels=None, hourly=None):
    """Return (X, meta) for all quarter-hours of the delivery days.
    meta holds y (may be NaN), the anchor/scale used to transform y, and the day."""
    s = targets[target]
    if hourly is None:
        hourly = target != "price" and is_hourly(s)
    days = pd.DatetimeIndex(days)
    idx_list = [delivery_index(d) for d in days]
    idx = idx_list[0].append(idx_list[1:])
    n = [len(i) for i in idx_list]
    day_of_row = days.repeat(n)

    # exclusive end of usable history of the target, per delivery day
    if target == "price":
        ends = pd.DatetimeIndex([local_midnight(d) for d in days])
    else:
        ends = pd.DatetimeIndex([measurement_end(d, hourly) for d in days])
    end_row = ends.repeat(n)
    full = pd.date_range(s.index[0], max(s.index[-1], idx[-1]), freq=STEP)
    s = s.reindex(full)

    def at(series, times, limit):
        v = series.reindex(times).to_numpy(float).copy()
        v[np.asarray(times >= limit)] = np.nan  # the cut-off mask
        return v

    X = calendar(idx)
    X["lead_h"] = (idx - end_row) / H
    lags = [1, 2, 3, 7, 14, 21]
    for k in lags:
        X[f"lag{k}d"] = at(s, idx - k * DAY, end_row)
    same = np.array([at(s, idx - k * DAY, end_row) for k in range(1, 9)])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        X["same_time_mean7"] = np.nanmean(same, axis=0)
        X["weekly_median"] = np.nanmedian(
            [X["lag7d"], X["lag14d"], X["lag21d"]], axis=0
        )
        X["same_time_latest"] = X["lag1d"].fillna(X["lag2d"])

    last = ends - STEP  # last usable timestamp of each day
    daily = {
        "last": s.ffill(limit=96),
        "mean2h": s.rolling(8, min_periods=4).mean(),
        "mean24h": s.rolling(96, min_periods=48).mean(),
        "min24h": s.rolling(96, min_periods=48).min(),
        "max24h": s.rolling(96, min_periods=48).max(),
        "mean7d": s.rolling(96 * 7, min_periods=96 * 3).mean(),
        "std7d": s.rolling(96 * 7, min_periods=96 * 3).std(),
        "cap": s.rolling(96 * 365, min_periods=96 * 30).max(),
    }
    for name, series in daily.items():
        X[name] = np.repeat(series.reindex(last).to_numpy(float), n)
    cap = X.pop("cap")

    w = weather_features(select_weather(target, weather), idx, hourly)
    X = pd.concat([X, w], axis=1)

    if target == "price":
        if fuels is not None:  # only closes of days strictly before D-1
            f = fuels.copy()
            f.index = f.index.tz_convert(None).normalize()
            f = f.asfreq("D").ffill(limit=7)
            vals = f.reindex(days - 2 * DAY)
            for c in f.columns:
                X[c] = np.repeat(vals[c].to_numpy(float), n)

    # target transformation: y_model = (y - anchor) / scale
    anchor = np.zeros(len(idx))
    scale = np.ones(len(idx))
    if target == "price":
        # fall back to the weekly level if D-1 prices are missing (ENTSO-E gap)
        anchor = X["mean24h"].fillna(X["mean7d"]).to_numpy()
    elif target == "load":
        anchor = X["weekly_median"].fillna(X["same_time_mean7"]).to_numpy()
    else:
        scale = cap.to_numpy()
    meta = pd.DataFrame(
        {
            "y": s.reindex(idx).to_numpy(float),
            "anchor": anchor,
            "scale": scale,
            "day": day_of_row,
        },
        index=idx,
    )
    X = X.astype("float32")
    X.attrs["hourly"] = hourly
    return X, meta
