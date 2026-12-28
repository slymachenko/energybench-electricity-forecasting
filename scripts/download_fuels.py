"""Optional price input: gas (TTF) and carbon daily closes from Yahoo Finance. Not tested.
Afterwards delete results/<zone>/cache/price_* and rerun backtest and selection."""

import pandas as pd
import requests

from ebforecast.config import DATA

START = pd.Timestamp("2024-03-01", tz="UTC")
END = pd.Timestamp("2026-12-01", tz="UTC")
# CO2.L is an exchange-traded product, used as a proxy for the EUA carbon price
TICKERS = {"gas_ttf": "TTF=F", "carbon_proxy": "CO2.L"}


def download_fuels() -> None:
    out = {}
    for name, ticker in TICKERS.items():
        response = requests.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            timeout=60,
            headers={"User-Agent": "Mozilla/5.0"},
            params={
                "period1": int(START.timestamp()),
                "period2": int(END.timestamp()),
                "interval": "1d",
            },
        )
        response.raise_for_status()
        result = response.json()["chart"]["result"][0]
        index = pd.to_datetime(result["timestamp"], unit="s", utc=True).normalize()
        closes = pd.Series(result["indicators"]["quote"][0]["close"], index=index)
        out[name] = closes[~closes.index.duplicated(keep="last")]
    pd.DataFrame(out).rename_axis("time_utc").to_csv(DATA / "fuels_daily.csv")
    print("done")


def main() -> None:
    download_fuels()


if __name__ == "__main__":
    main()
