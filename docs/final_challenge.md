# Final Challenge

The setting is the one of [EnergyBench](https://energybench.foretec.co), an open, live benchmark where dozens of forecasting models (foundation models, gradient boosting, linear models, the grid operators' own forecasts) solve exactly this task every day. You will build your own pipeline and compare it with theirs on the same days and the same ground truth.

## Why 11:30?

Electricity for day D is traded in a European auction whose bids are due at **12:00 on D−1** (the SDAC gate closure). A forecast is only useful to a trader if it is ready before then, so the forecast is issued at 11:30 with the information public at that moment.

| Time (local) | What happens |
| --- | --- |
| D−2 ~13:00 | Day-ahead prices for D−1 are published |
| D−1 10:30 | Last load / wind / solar measurements you can use (about one hour of publication delay) |
| D−1 11:30 | **Forecast is issued** (data cut-off) |
| D−1 12:00 | Auction gate closes |
| D−1 ~13:00 | Prices for D are published → price forecasts can be scored |
| D+1 | Measured load, wind and solar for D are published → scored |

So the lead times go from 12.5 hours (00:00 on D) to about 36 hours (23:45 on D). For load, wind and solar your model must also cover the unscored gap from 10:30 on D−1 to midnight.

## Targets and zones

| Target | Unit | What it is |
| --- | --- | --- |
| `price` | EUR/MWh | day-ahead market price |
| `load` | MW | total electricity consumption |
| `wind` | MW | wind generation, onshore + offshore |
| `solar` | MW | solar generation |
- **Zone:** **each group picks one of BE, FR, DE-LU**. These are the zones where ENTSO-E data measures the same quantities that EnergyBench scores (for NL and DK the benchmark uses other national sources).
- **Resolution:** 15 minutes, i.e. 96 values per target per day. Clock-change days have 92 (March) or 100 (October) values.
- **Output per issue day:** for each target, a point forecast and the quantiles 0.1, 0.2, …, 0.9.

## The rule: no information from the future

Your forecast for day D may only use what was public at 11:30 on D−1:

- **Prices:** up to the end of D−1.
- **Load, wind, solar:** measurements up to 10:30 on D−1.
- **Weather:** only weather **forecasts** that had been issued before 11:30 on D−1. Never observed weather or reanalysis (ERA5) as model inputs: they are more accurate than anything you have at 11:30, so your backtest would look better than your model really is.
- **Model training:** any history that ends before the issue day.

Breaking this rule is the most common way to get excellent backtest scores with a model that does not work. It will be checked during the oral exam.

## Data sources

| Source | What | Access |
| --- | --- | --- |
| [ENTSO-E Transparency Platform](https://transparency.entsoe.eu) | Prices, load, wind, solar for years back; the source EnergyBench scores against | Free, needs an API token (see below) |
| [Energy-Charts](https://api.energy-charts.info) (Fraunhofer ISE) | Same quantities, republished from ENTSO-E | Free, no key. Some countries are hourly only (e.g. BE), and rate-limited |
| [Open-Meteo, Previous Model Runs API](https://open-meteo.com/en/docs/previous-runs-api) | Archived weather **forecasts** from ICON-EU, GFS, ECMWF IFS, from about Jan–Mar 2024 | Free for non-commercial use, < 10,000 calls a day, no key |
| [EnergyBench](https://energybench.foretec.co) | Ground truth for the test days, and every benchmark model's forecasts | Free, CC BY 4.0, plain JSON files |
| ENTSO-E day-ahead load forecast (A65, optional) | The grid operator's own load forecast, published by 10:00 on D−1 | ENTSO-E token. A useful input for **price**; for **load** it is the benchmark to beat, not an input |
| Gas (TTF) and carbon (EUA) prices (optional) | Daily closes, drivers of electricity prices | e.g. Yahoo Finance; use only closes of days before D−1 |

<aside>
🔑

**Get your ENTSO-E token now: it can take up to 3 working days.** Following [ENTSO-E's guide](https://transparencyplatform.zendesk.com/hc/en-us/articles/12845911031188-How-to-get-security-token): (1) on [https://transparency.entsoe.eu](https://transparency.entsoe.eu) click "Sign In", then "Register", and confirm your account through the link sent by email; (2) email [transparency@entsoe.eu](mailto:transparency@entsoe.eu) with "RESTful API access" in the subject line and your registered email address in the body; (3) when the confirmation email arrives, log in, open "My Account" and generate a security token. Never commit the token to git. Until it arrives, use Energy-Charts.

</aside>

### Which weather forecast is fair?

Open-Meteo offers several "historical" products; only one matches the task:

- **Previous Model Runs API**, variable `X_previous_day2` (forecast issued 48 h before its valid time): always available before 11:30 on D−1 for every hour of D. **Use this one.**
- `X_previous_day1` (24 h before): for most hours of D it was issued *after* the cut-off. **Leak.**
- **Historical Forecast API**: stitches the first few hours of successive runs together, so its lead times are a few hours, not 12–36. **Leak.**
- **Historical Weather API / ERA5**: observed weather. **Leak** (fine for exploring the data, not as model input).

## Course scripts

The folder [`final_challenge/`](https://github.com/nepslor/B5203E-TSAF/tree/main/final_challenge) in the course repository downloads the data and plots it. It needs only `pandas`, `requests` and `plotly` (already in the course environment and in Colab). Every script has `--help`; details are in the folder's README.

```bash
cd final_challenge
export ENTSOE_TOKEN=...          # or add --source energycharts to the first command
python download_targets.py --zone BE --start 2024-03-01 --end 2026-11-29
python download_weather.py --zone BE --point northsea:51.6:2.9 --start 2024-03-01 --end 2026-11-29
python plot_data.py --zone BE --targets data/targets_BE_2024-03-01_2026-11-29.csv \
                    --weather data/weather_BE_2024-03-01_2026-11-29.csv
```

- `download_targets.py`: price, load, wind (onshore, offshore, total) and solar for one zone, from ENTSO-E (default) or Energy-Charts. Writes one CSV on a **15-minute UTC grid** and reports missing values.
- `download_weather.py`: weather forecasts from Open-Meteo's Previous Model Runs API for the zone's default point and/or your own points (`--point name:lat:lon`, repeatable), from three weather models. Temperature, cloud cover, irradiance (global, direct, diffuse), wind speed at 10 m and 100 m. Uses 2-day-ahead forecasts by default and refuses 1-day-ahead ones unless you pass `--allow-leak`.
- `plot_data.py`: one interactive HTML page with summary statistics, the targets and the weather over time (zoomable), each target against its weather driver, and day × time-of-day heatmaps.
- `zones.py`: zone codes and default weather points (BE, NL, FR, DE-LU, DK1, DK2, CH, AT).

The scripts give you a starting point, not a feature set: one weather point is a poor summary of a whole country. Choosing better locations (offshore wind areas, sunny regions, big cities) and building good features is part of the challenge.

## Evaluation

**Test period:** issue days **16 October – 29 November 2026** (deliveries 17 Oct – 30 Nov), except 15 November, which has no actuals: 44 days in all. This is the stretch of EnergyBench's live runs where all three zones and most of the strongest benchmark models have forecasts every day. For each issue day you produce the forecast as if it were 11:30 on D−1, using only the information allowed above.

**Training and validation:** use only data before the test period for training and for every choice you make (features, models, hyperparameters). A good set-up is a rolling-origin backtest on e.g. January – mid-October 2026 (see week 11). During the test period your model may be retrained, but only on data available at each issue time.

**The test period is in the past, so its data is already public.** Your submitted code must regenerate your test forecasts from scratch, and it will be checked for leaks: test-period data used for training or tuning, weather forecasts issued after the cut-off, measurements later than 10:30 on D−1.

**Ground truth:** the actual values published by EnergyBench for each day, in `https://energybench.foretec.co/data/days/YYYY-MM-DD.json` (field `series.<ZONE>_<target>.actual`; DE-LU is called `DE`). These are fixed files, so everyone is scored on the same numbers, and they include the benchmark models' forecasts for comparison.

**Metrics** (per target, over the whole test period):

- **MAE** and **RMSE** of the point forecast.
- **Relative MAE** against the seasonal naive baseline $\hat y_t^{\text{base}} = y_{t-7\,\text{days}}$ (same quarter-hour one week earlier). Below 1 beats the baseline. This is EnergyBench's main score, so your numbers are directly comparable with its leaderboard:

$$
\text{Rel. MAE} = \frac{\sum_t |\hat y_t - y_t|}{\sum_t |\hat y_t^{\text{base}} - y_t|}
$$

- **Relative WIS** (weighted interval score) for the quantile forecast, as defined on EnergyBench's [methodology page](https://energybench.foretec.co/methodology.html). It uses your median $q_{0.5}$ and the four central intervals $[l_k, u_k]$ = 10–90%, 20–80%, 30–70% and 40–60% ($\alpha_k$ = 0.2, 0.4, 0.6, 0.8), so $K = 4$:

$$
\text{WIS} = \frac{1}{K + \tfrac12}\left(\tfrac12\,|y - q_{0.5}| + \sum_{k=1}^{K} \frac{\alpha_k}{2}\,\text{IS}_{\alpha_k}\right), \qquad \text{IS}_{\alpha} = (u - l) + \frac{2}{\alpha}(l - y)_+ + \frac{2}{\alpha}(y - u)_+
$$

- The interval score $\text{IS}_\alpha$ is the width of the interval plus a penalty for every miss outside it, so WIS rewards bands that are both narrow and calibrated. With these quantiles, WIS equals twice the average pinball loss over q10…q90.
- **Rel. WIS** is computed like Rel. MAE: WIS summed over all quarter-hours of the test period, divided by the same sum for the baseline. Below 1 beats the baseline.
- **Baseline quantiles:** the baseline is only needed to *score* a forecast (the denominator of Rel. MAE and Rel. WIS), never as a model input, and you can build it yourself for any period. EnergyBench's baseline is sktime's `NaiveForecaster(strategy="last", sp=672)`, fitted each day on the last 28 days of history: a symmetric normal band of constant width around last week's value,

$$
q_\tau = y_{t-7\,\text{days}} + \sigma\,\Phi^{-1}(\tau), \qquad \sigma = \sqrt{\frac{1}{n}\sum_{s} \left(y_s - y_{s-7\,\text{days}}\right)^2}
$$

where the sum runs over the week-on-week differences inside the 28 days of history available at the cut-off (up to the end of D−1 for price, up to 10:30 on D−1 for load, wind and solar). This reproduces EnergyBench's widths to within about 1%.

- **Which baseline when:** in your **validation** period, compute the baseline yourself with the rule above. On the **test** days, use EnergyBench's own baseline from the daily files (fields `models.naive_weekly.p`, `.lo` = q10 and `.hi` = q90, so $\sigma = (\text{hi} - \text{p}) / 1.2816$), so your scores match the leaderboard exactly.
- **Coverage** of the 10–90% interval: the share of actual values inside it. It should be close to 80%; lower means the bands are too narrow, higher means too wide. A diagnostic, not part of the score.

**Reference values** (EnergyBench live runs, 2 Oct – 29 Nov 2026, Rel. MAE averaged over all 24 series: 4 targets × 6 zones):

| Model | Inputs | Rel. MAE | Rel. WIS |
| --- | --- | --- | --- |
| Lowest Rel. MAE on the leaderboard (`t0_gamma_cov`) | history + weather forecasts | 0.38 | 0.35 |
| Best history-only model (`timeh2o`) | history only | 0.60 | 0.54 |
| LightGBM on own lags (`lgbm_lags`) | history only | 0.71 | 0.62 |
| Naive, same quarter-hour yesterday | history only | 0.93 | 0.96 |
| Naive, same quarter-hour last week | history only | 1.00 | 1.00 |

Best per target (any model): price 0.27, wind 0.17, solar 0.37, load 0.52.

Rough guide: below about 0.6 you are beating every model that ignores the weather; below about 0.4 you are competitive with the top of the leaderboard.

## Deliverables

- **Code:** a reproducible pipeline (repository or notebook) that, given an issue date, downloads or loads the data available at 11:30 on D−1 and writes the forecast. Someone else must be able to rerun it. You’ll be evaluated on the same points of the mini challenge
- **Forecasts:** one CSV for the whole test period with columns `issue_date, target, time_utc, point, q10, q20, …, q90` (96 rows per target per issue day, 92/100 on clock-change days).
- **Oral exam:** each group member presents one part, and everyone must be able to answer questions on any part.

## Tips and common pitfalls

- **Start with the baselines:** same quarter-hour yesterday and last week. Every model must beat them, and they catch bugs in your evaluation code.
- **Time zones:** all scripts write UTC. Day D is 00:00–24:00 *local* time: 23:00–23:00 UTC in winter, 22:00–22:00 UTC in summer.
- **Gaps:** ENTSO-E data has holes. Check them before training and decide how to handle them: drop, impute, or use a model that tolerates missing values.
- **Price data changed resolution:** prices are quarter-hourly since 1 Oct 2025, hourly before.
- **Solar is capacity-driven:** installed solar capacity grows every year, so last year's MW are not this year's. Consider modelling the capacity factor.
- **One model per target is fine:** the best approach for wind is not the best for price. Mixing models across targets is allowed and often wins.

# Deadline and final mark weight

- **40%**: final project
- 15 of Jan

[Minichallenge common feedback](https://app.notion.com/p/Minichallenge-common-feedback-062d44de4aa38218a12201da68fe33c0?pvs=21)