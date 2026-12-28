# Energybench Electricity Forecasting

Quarter-hourly day-ahead forecasts (point and quantiles $q_{10}..q_{90}$) of **price, load, wind and solar**, issued as of 11:30 on $D-1$ for delivery day $D$.

## Setup

Using Python 3.11 or newer:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[notebooks,dev]"
```

### Data Download

Following [ENTSO-E's guide](https://transparencyplatform.zendesk.com/hc/en-us/articles/12845911031188-How-to-get-security-token):

1. On [https://transparency.entsoe.eu](https://transparency.entsoe.eu) click "Sign In", then "Register", and confirm your account through the link sent by email;
2. Email [transparency@entsoe.eu](mailto:transparency@entsoe.eu) with "RESTful API access" in the subject line and your registered email address in the body;
3. When the confirmation email arrives, log in, open "My Account" and generate a security token.

To download the data run the following scripts from the [final_challenge/ directory](https://github.com/nepslor/B5203E-TSAF/tree/main/final_challenge):

```bash
ENTSOE_TOKEN=<TOKEN> python external/B5203E-TSAF/final-challenge/download_targets.py --zone DE-LU --start 2024-03-01 --end 2026-11-30 --out data/targets_DE-LU_2024-03-01_2026-11-30.csv

python external/B5203E-TSAF/final-challenge/download_weather.py --zone DE-LU --start 2024-03-01 --end 2026-11-30 \
  --out data/weather_DE-LU_2024-03-01_2026-11-30.csv \
  --point north_sea:54.3:6.5 --point baltic:54.7:13.3 --point schleswig:54.5:9.2 \
  --point lowersaxony:53.0:8.5 --point brandenburg:52.3:13.8 --point saxonyanhalt:51.9:11.7 \
  --point bavaria:48.7:12.0 --point ruhr:51.45:7.01 --point berlin:52.52:13.40 \
  --point hamburg:53.55:9.99 --point frankfurt:50.11:8.68 --point stuttgart:48.78:9.18 \
  --point munich:48.14:11.58 --point luxembourg:49.61:6.13 --point denmark:56.0:9.0 \
  --point netherlands:52.4:4.8 --point france:48.85:2.35 --point poland:52.2:19.0 \
  --point austria:48.0:16.4
```

Optionally downloaded data can be visualized:

```bash
python external/B5203E-TSAF/final-challenge/plot_data.py --zone DE-LU --targets data/targets_DE-LU_2024-03-01_2026-11-30.csv --weather data/weather_DE-LU_2024-03-01_2026-11-30.csv --out results/targets_DE-LU_2024-03-01_2026-11-30.html
```

## Run

```bash
  python scripts/run_backtest.py  # base model forecasts, cached in results/<zone>/cache/
  python scripts/select_model.py  # results/selected.json (validation days only)
  python scripts/make_forecasts.py  # results/forecasts_test.csv (+ scores with --score)
```
