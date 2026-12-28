"""Walk forward over validation and test. Cached per target/model/block, so it can be resumed."""

import time
from argparse import ArgumentParser
from argparse import Namespace

from ebforecast.config import RESULTS
from ebforecast.config import TARGETS
from ebforecast.data import load_fuels
from ebforecast.data import load_targets
from ebforecast.data import load_weather
from ebforecast.features import build
from ebforecast.pipeline import MODELS
from ebforecast.pipeline import all_days
from ebforecast.pipeline import backtest_folds
from ebforecast.pipeline import folds


def argparse() -> Namespace:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--budget", type=float, help="stop cleanly after about this many seconds"
    )
    return parser.parse_args()


def run_backtest(budget: float | None = None) -> None:
    start = time.time()
    targets = load_targets()
    weather = load_weather()
    fuels = load_fuels()
    days = all_days(targets, weather)
    cache = RESULTS / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    for target in TARGETS:
        cached = len(list(cache.glob(f"{target}_*.npz")))
        if cached == len(MODELS) * len(list(folds(days))):
            continue
        X, meta = build(target, targets, weather, days, fuels)
        left = budget - (time.time() - start) if budget else None
        out_of_time = left is not None and left <= 0
        if (
            out_of_time
            or backtest_folds(target, X, meta, days, cache, budget=left, log=True)
            is None
        ):
            print("budget reached, run again to continue")
            return
    print("ALL DONE")


def main() -> None:
    args = argparse()
    run_backtest(args.budget)


if __name__ == "__main__":
    main()
