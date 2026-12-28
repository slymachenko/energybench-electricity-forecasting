"""Choose ensemble weight and calibration using only validation days.
Writes results/selected.json and results/validation_scores.csv."""

import json
from argparse import ArgumentParser
from argparse import Namespace

import pandas as pd

from ebforecast.config import RESULTS
from ebforecast.config import TARGETS
from ebforecast.data import load_targets
from ebforecast.data import load_weather
from ebforecast.selection import select


def argparse() -> Namespace:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--targets",
        nargs="+",
        default=TARGETS,
        help="subset to (re)select; others are kept",
    )
    return parser.parse_args()


def select_model(todo: list[str]) -> None:
    path = RESULTS / "selected.json"
    csv = RESULTS / "validation_scores.csv"
    chosen = json.loads(path.read_text()) if path.exists() else {}
    tables = [pd.read_csv(csv).query("target not in @todo")] if csv.exists() else []
    targets = load_targets()
    weather = load_weather()
    for target in todo:
        chosen[target], table, _ = select(target, targets, weather)
        tables.append(table)
        print(target, "->", chosen[target], flush=True)
        path.write_text(json.dumps(chosen, indent=2))
        pd.concat(tables).to_csv(csv, index=False)
    print(pd.concat(tables).round(3).to_string(index=False))


def main() -> None:
    args = argparse()
    select_model(args.targets)


if __name__ == "__main__":
    main()
