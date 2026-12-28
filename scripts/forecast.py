"""Forecast a single issue date from scratch, using only information public at 11:30 on that date.
python scripts/forecast.py --issue-date 2026-10-16 [--check]"""

import json
import time
from argparse import ArgumentParser
from argparse import Namespace

import numpy as np
import pandas as pd

from ebforecast.config import QCOLS
from ebforecast.config import RESULTS
from ebforecast.config import TARGETS
from ebforecast.data import load_fuels
from ebforecast.data import load_targets
from ebforecast.data import load_weather
from ebforecast.data import snapshot
from ebforecast.features import build
from ebforecast.pipeline import FIRST_TRAIN_DAY
from ebforecast.pipeline import backtest_folds
from ebforecast.pipeline import final_quantiles
from ebforecast.pipeline import folds
from ebforecast.pipeline import to_frame


def argparse() -> Namespace:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--issue-date", required=True)
    parser.add_argument("--targets", nargs="+", default=TARGETS)
    parser.add_argument(
        "--check", action="store_true", help="compare with results/forecasts_test.csv"
    )
    return parser.parse_args()


def check_against_test_forecasts(forecasts: pd.DataFrame) -> None:
    reference = pd.read_csv(RESULTS / "forecasts_test.csv")
    merged = forecasts.merge(
        reference, on=["issue_date", "target", "time_utc"], suffixes=("", "_ref")
    )
    diff = max(np.abs(merged[c] - merged[c + "_ref"]).max() for c in QCOLS)
    print(f"matched {len(merged)}/{len(forecasts)} rows, largest difference {diff:.6f}")
    matches = len(merged) == len(forecasts) and diff < 0.01
    assert matches, "forecast from truncated data differs: possible leak"


def forecast(issue_date: str, target_names: list[str], check: bool = False) -> None:
    day = pd.Timestamp(issue_date) + pd.Timedelta(days=1)
    targets, weather = snapshot(load_targets(), load_weather(), issue_date)
    fuels = load_fuels()
    chosen = json.loads((RESULTS / "selected.json").read_text())
    days = pd.date_range(FIRST_TRAIN_DAY, day, freq="D")
    frames = []
    for target in target_names:
        start = time.time()
        X, meta = build(target, targets, weather, days, fuels)
        # blocks needed: the one containing the delivery day, plus the calibration history
        reach = day - pd.Timedelta(days=chosen[target]["calibration_days"] + 2)
        need = [first for first, last in folds(days) if last >= reach]
        preds = backtest_folds(target, X, meta, days, only=need)
        q = final_quantiles(target, preds, meta, chosen[target])
        now = (meta.day == day).to_numpy()
        frames.append(to_frame(target, q[now], meta[now]))
        print(target, f"done in {time.time() - start:.0f}s", flush=True)
    forecasts = pd.concat(frames, ignore_index=True)
    path = RESULTS / f"forecast_{issue_date}.csv"
    forecasts.to_csv(path, index=False)
    print("written", path, forecasts.shape)
    if check:
        check_against_test_forecasts(forecasts)


def main() -> None:
    args = argparse()
    forecast(args.issue_date, args.targets, args.check)


if __name__ == "__main__":
    main()
