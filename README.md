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
ENTSOE_TOKEN=<TOKEN> python external/B5203E-TSAF/final-challenge/download_targets.py --zone BE --start 2024-03-01 --end 2026-11-30 --out data/targets_BE_2024-03-01_2026-11-30.csv

python external/B5203E-TSAF/final-challenge/download_weather.py --zone BE --start 2024-03-01 --end 2026-11-30 --out data/weather_BE_2024-03-01_2026-11-30.csv \
  --point northsea:51.6:2.9 --point antwerp:51.22:4.40 --point westflanders:51.0:3.1 \
  --point limburg:50.93:5.34 --point liege:50.63:5.57 --point namur:50.47:4.87 \
  --point ardennes:50.0:5.72 --point de_north:53.5:8.0 --point de_south:48.8:11.0 \
  --point paris:48.85:2.35 --point nl:52.4:4.8
```

Optionally downloaded data can be visualized:

```bash
python external/B5203E-TSAF/final-challenge/plot_data.py --zone BE --targets data/targets_BE_2024-03-01_2026-11-30.csv --weather data/weather_BE_2024-03-01_2026-11-30.csv --out results/targets_BE_2024-03-01_2026-11-30.html
```
