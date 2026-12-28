"""Scoring reads each EnergyBench file by issue date. Uses mock files with made-up values."""

import json
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

from ebforecast import evaluation
from ebforecast.config import SETTINGS
from ebforecast.data import delivery_index


def test_files_are_matched_by_issue_date():
    folder = Path(tempfile.mkdtemp())
    # includes the 100 quarter-hour day when clocks go back
    days = pd.date_range("2026-10-23", "2026-10-26")
    for number, day in enumerate(days):
        n = len(delivery_index(day))
        issue = str((day - pd.Timedelta(days=1)).date())
        naive = {"p": [number + 1] * n, "lo": [number] * n, "hi": [number + 2] * n}
        series = {
            f"{SETTINGS['energybench']}_load": {
                "actual": [number] * n,
                "models": {"naive_weekly": naive},
            }
        }
        content = {
            "issue_date": issue,
            "delivery_date": str(day.date()),
            "series": series,
        }
        (folder / f"{issue}.json").write_text(json.dumps(content))
    index = delivery_index(days[0]).append([delivery_index(d) for d in days[1:]])
    day_of_row = days.repeat([len(delivery_index(d)) for d in days])
    meta = pd.DataFrame({"day": day_of_row}, index=index)

    original = evaluation.ENERGYBENCH
    evaluation.ENERGYBENCH = folder
    try:
        actual, point, _ = evaluation.energybench("load", meta)
    finally:
        evaluation.ENERGYBENCH = original

    evaluation.ENERGYBENCH = folder
    try:
        rows = evaluation.benchmark_comparison(
            "load", meta, np.tile(actual[:, None], 9)
        )
    finally:
        evaluation.ENERGYBENCH = original
    assert rows[0]["model"] == "naive_weekly"
    assert rows[0]["relMAE"] == 1
    assert rows[0]["our_relMAE_same_points"] == 0

    expected = np.repeat(np.arange(len(days)), [len(delivery_index(d)) for d in days])
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(point, expected + 1)


if __name__ == "__main__":
    test_files_are_matched_by_issue_date()
    print("passed test_files_are_matched_by_issue_date")
