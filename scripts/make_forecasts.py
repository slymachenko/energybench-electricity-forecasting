"""Write results/<zone>/forecasts_test.csv; with --score also evaluate it on the test period."""

import json
from argparse import ArgumentParser
from argparse import Namespace

import numpy as np
import pandas as pd

from ebforecast.config import RESULTS
from ebforecast.config import TARGETS
from ebforecast.config import ZONE
from ebforecast.data import load_targets
from ebforecast.data import load_weather
from ebforecast.evaluation import benchmark_comparison
from ebforecast.evaluation import evaluate_target
from ebforecast.evaluation import forecast_frame
from ebforecast.evaluation import has_energybench
from ebforecast.evaluation import load_test


def argparse() -> Namespace:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--score",
        action="store_true",
        help="also write test_scores.csv and test_dm.csv",
    )
    return parser.parse_args()


def make_forecasts(score: bool = False) -> None:
    targets = load_targets()
    weather = load_weather()
    chosen = json.loads((RESULTS / "selected.json").read_text())
    frames = []
    loaded = {}
    for target in TARGETS:
        meta, base, qs = load_test(target, targets, weather, chosen)
        frames.append(forecast_frame(target, meta, qs))
        loaded[target] = (meta, base, qs)

    forecasts = pd.concat(frames, ignore_index=True)
    assert not forecasts.isna().any().any(), "missing forecasts"
    forecasts.to_csv(RESULTS / "forecasts_test.csv", index=False)
    print(
        f"{ZONE} forecasts_test.csv: {len(forecasts)} rows, "
        f"issue days {forecasts.issue_date.min()} to {forecasts.issue_date.max()}"
    )

    # scoring comes after the CSV is written, so a problem there cannot lose the forecasts
    if score:
        rows = []
        dm_rows = []
        benchmark_rows = []
        for target in TARGETS:
            target_rows, target_dm_rows, data = evaluate_target(target, *loaded[target])
            rows += target_rows
            dm_rows += target_dm_rows
            if has_energybench():
                benchmark_rows += benchmark_comparison(target, data["meta"], data["q"])
                # a large gap means the training data and the ground truth differ
                gap = np.nanmean(np.abs(data["y"] - data["local_y"]))
                print(
                    f"{target}: mean difference between EnergyBench and local actuals {gap:.1f}"
                )
        scores = pd.DataFrame(rows)
        dm = pd.DataFrame(dm_rows)
        scores.to_csv(RESULTS / "test_scores.csv", index=False)
        dm.to_csv(RESULTS / "test_dm.csv", index=False)
        print(
            "ground truth:",
            "EnergyBench" if has_energybench() else "local ENTSO-E file",
        )
        print(scores.round(3).to_string(index=False))
        print(dm.round(4).to_string(index=False))
        if benchmark_rows:
            benchmarks = pd.DataFrame(benchmark_rows).sort_values(["target", "relMAE"])
            benchmarks.to_csv(RESULTS / "benchmark_comparison.csv", index=False)
            print(benchmarks.round(3).to_string(index=False))


def main() -> None:
    args = argparse()
    make_forecasts(args.score)


if __name__ == "__main__":
    main()
