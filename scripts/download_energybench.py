"""Download the EnergyBench daily files (ground truth and benchmark baseline) for the test period."""

import pandas as pd
import requests

from ebforecast.config import DATA
from ebforecast.config import NO_ACTUALS
from ebforecast.config import TEST_END
from ebforecast.config import TEST_START


def download_energybench() -> None:
    out = DATA / "energybench"
    out.mkdir(parents=True, exist_ok=True)
    one_day = pd.Timedelta(days=1)
    # files are named by issue date: one day before each delivery day
    for date in pd.date_range(
        pd.Timestamp(TEST_START) - one_day, pd.Timestamp(TEST_END) - one_day
    ):
        day = str(date.date())
        response = requests.get(
            f"https://energybench.foretec.co/data/days/{day}.json", timeout=60
        )
        # the day without actuals may have no file at all
        if response.status_code == 404 and str((date + one_day).date()) in NO_ACTUALS:
            print(day, "not published, skipped")
            continue
        response.raise_for_status()
        (out / f"{day}.json").write_bytes(response.content)
        print(day)


def main() -> None:
    download_energybench()


if __name__ == "__main__":
    main()
