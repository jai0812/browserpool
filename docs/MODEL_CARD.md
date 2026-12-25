# Model card: demand forecasts

**Status:** research. These models have been tested only on simulated demand, including one final test on held-out data.

**Task:** predict how many browser requests will arrive in the next 15, 30, 60 and 120 seconds. Each model gives five levels, from the median (50%) to a near-worst case (99%), so a controller can choose how cautious to be.

**Not for:** real traffic without new validation, billing, or predicting how long sessions last.

## Models
| ID | Name in code | Idea |
|---|---|---|
| – | `constant` | Average training demand |
| M0 | `persistence` | The latest 15 seconds continue |
| M1 | `seasonal_naive` | Same local time on earlier days. The chosen version averages up to seven days of the same kind (weekday or weekend) over a slightly wider window |
| M2 | `ewma` | Decaying average, the same estimate used by the target-tracking policy |
| M3 | `poisson_linear` | Poisson regression |
| M4 | `tree_poisson` | LightGBM predicting the average, plus a measured spread |
| M5 | `tree_quantile` | LightGBM predicting each level directly |
| M6 | any of the above, calibrated | Levels shifted to match recent coverage |

## Data and inputs
- **Training:** the first 28 days of each simulated customer, one model per horizon. The last 7 of those days set the number of trees or the spread; the model is then refitted on all 28.
- **Inputs:** 31 features from past demand and the local calendar, listed in `forecasting/features.py`. They use no information about the pool, so one forecast can serve every policy.
- **Delay and gaps:** an input uses only counts already published. Missing counts are never treated as zero.

## Results
See [the report](results/forecasts-development.md) and [E02](EXPERIMENTS.md). Coverage of the 95% level was within about 1 percentage point of ideal for the chosen models.

## Use in scaling policies
Models are retrained each day on the previous 28 days. In the final test, policies using these forecasts cut the cost above cold start by 10% to 37% on random surges, scheduled batches and the combined scenario. On most other known demand they made little or no difference ([E03](EXPERIMENTS.md)). Lower forecast error did not always mean lower cost.

Under other start-up times, traffic and prices, savings on batches and combined demand mostly survived, while random surges were less certain ([E08](EXPERIMENTS.md)). Policy settings must be tuned again when traffic or start-up times change.

If a forecast is missing, invalid or out of date, the policy falls back to cautious target tracking.

## Known weaknesses
- **Lasting changes in demand:** after demand rose 2.5 times (W05), every learned model did worse than the moving average, because none had been retrained. In Phase 4 a drift guard hands control to target tracking when this happens; daily retraining alone changed little.
- **Surprise surges:** models can notice a surge that has begun, but cannot predict its start.
- **Busy moments:** in W14, the chosen model's 95% level covered 93.9% of outcomes at the busiest times.

## Saved models
Models are stored as JSON, which cannot run code when opened. Loading fails if the features or levels differ from the current version.
