# forecasts-development

Simulated demand. Settings tuned on seed 11, judged on seeds [17, 23], days 38 to 45. Test days were not read.

## Forecast loss, 30 seconds ahead
Average pinball loss in requests; lower is better. No calibration. `true_rate` knows the hidden arrival rate, so no real model can be expected to reach it.

| Demand | constant | persistence | seasonal_naive | ewma | poisson_linear | tree_poisson | tree_quantile | true_rate | Chosen in tuning |
|---|---|---|---|---|---|---|---|---|---|
| w01-stationary (standard) | 0.5036 | 0.5534 | 0.5036 | 0.5038 | 0.5037 | 0.5035 | 0.5036 | 0.5036 | constant |
| w02-seasonal (standard) | 0.8190 | 0.6571 | 0.4393 | 0.4443 | 0.4407 | 0.4396 | 0.4405 | 0.4381 | seasonal_naive |
| w03-scheduled-batches (standard) | 0.4241 | 0.4217 | 0.3717 | 0.3733 | 0.3704 | 0.3532 | 0.3574 | 0.3514 | tree_poisson |
| w04-random-pulses (standard) | 0.8750 | 0.6761 | 0.8804 | 0.7370 | 0.6700 | 0.5976 | 0.6108 | 0.5114 | tree_poisson |
| w05-step-change (standard) | 3.1951 | 2.1229 | 0.6795 | 0.6851 | 0.7620 | 0.8203 | 0.7439 | 0.6771 | ewma |
| w06-clustered-bursts (standard) | 1.4222 | 0.8675 | 1.4295 | 0.9468 | 0.8286 | 0.8127 | 0.8108 | 0.4377 | tree_poisson |
| w07-long-sessions (standard) | 0.4052 | 0.4007 | 0.3528 | 0.3539 | 0.3518 | 0.3519 | 0.3518 | 0.3512 | seasonal_naive |
| w08-mixed-profiles (standard) | 0.5867 | 0.5648 | 0.4452 | 0.4483 | 0.4448 | 0.4448 | 0.4444 | 0.4435 | seasonal_naive |
| w08-mixed-profiles (heavy) | 0.2441 | 0.2462 | 0.2284 | 0.2296 | 0.2278 | 0.2275 | 0.2280 | 0.2273 | seasonal_naive |
| w09-dwell-shift (standard) | 0.3902 | 0.3950 | 0.3908 | 0.3905 | 0.3904 | 0.3904 | 0.3902 | 0.3902 | constant |
| w10-quiet-hours (standard) | 0.8575 | 0.5857 | 0.4075 | 0.4179 | 0.4124 | 0.4014 | 0.4028 | 0.4002 | tree_poisson |
| w11-slow-failing-boots (standard) | 0.6259 | 0.6512 | 0.5007 | 0.5043 | 0.5004 | 0.5005 | 0.5003 | 0.4999 | seasonal_naive |
| w12-capacity-cap (standard) | 1.5610 | 1.0464 | 0.6688 | 0.6795 | 0.6720 | 0.6687 | 0.6698 | 0.6665 | seasonal_naive |
| w13-telemetry-defects (standard) | 0.6817 | 0.6766 | 0.4967 | 0.5010 | 0.4968 | 0.4966 | 0.4964 | 0.4952 | seasonal_naive |
| w14-combined (standard) | 1.0680 | 0.6886 | 1.0151 | 0.6598 | 0.6262 | 0.5971 | 0.5972 | 0.3876 | tree_poisson |

## Improvement over `ewma`, 30 seconds ahead
Every learned model, whether or not it was chosen. 95% intervals in brackets.

| Demand | poisson_linear | tree_poisson | tree_quantile | true_rate |
|---|---|---|---|---|
| w01-stationary (standard) | +0.0% (-0.0% to +0.1%) | +0.1% (+0.0% to +0.1%) | +0.0% (+0.0% to +0.1%) | +0.0% |
| w02-seasonal (standard) | +0.8% (+0.7% to +0.9%) | +1.1% (+0.9% to +1.2%) | +0.9% (+0.8% to +1.0%) | +1.4% |
| w03-scheduled-batches (standard) | +0.8% (+0.4% to +1.1%) | +5.4% (+3.7% to +6.9%) | +4.3% (+2.8% to +5.6%) | +5.9% |
| w04-random-pulses (standard) | +9.1% (+7.8% to +10.5%) | +18.9% (+15.9% to +21.6%) | +17.1% (+13.8% to +20.6%) | +30.6% |
| w05-step-change (standard) | -11.2% (-11.8% to -10.6%) | -19.7% (-20.1% to -19.4%) | -8.6% (-8.8% to -8.3%) | +1.2% |
| w06-clustered-bursts (standard) | +12.5% (+11.7% to +13.2%) | +14.2% (+13.1% to +15.1%) | +14.4% (+13.3% to +15.3%) | +53.8% |
| w07-long-sessions (standard) | +0.6% (+0.4% to +0.7%) | +0.6% (+0.4% to +0.7%) | +0.6% (+0.4% to +0.7%) | +0.8% |
| w08-mixed-profiles (standard) | +0.8% (+0.7% to +0.9%) | +0.8% (+0.7% to +0.9%) | +0.9% (+0.8% to +1.0%) | +1.1% |
| w08-mixed-profiles (heavy) | +0.8% (+0.6% to +1.0%) | +0.9% (+0.7% to +1.1%) | +0.7% (+0.5% to +0.9%) | +1.0% |
| w09-dwell-shift (standard) | +0.0% (-0.1% to +0.1%) | +0.0% (-0.0% to +0.1%) | +0.1% (-0.0% to +0.2%) | +0.1% |
| w10-quiet-hours (standard) | +1.3% (+1.1% to +1.5%) | +4.0% (+3.8% to +4.1%) | +3.6% (+3.5% to +3.8%) | +4.2% |
| w11-slow-failing-boots (standard) | +0.8% (+0.7% to +0.9%) | +0.7% (+0.7% to +0.8%) | +0.8% (+0.7% to +0.9%) | +0.9% |
| w12-capacity-cap (standard) | +1.1% (+1.0% to +1.2%) | +1.6% (+1.5% to +1.7%) | +1.4% (+1.3% to +1.6%) | +1.9% |
| w13-telemetry-defects (standard) | +0.8% (+0.7% to +0.9%) | +0.9% (+0.7% to +1.0%) | +0.9% (+0.8% to +1.0%) | +1.1% |
| w14-combined (standard) | +5.1% (+4.4% to +5.7%) | +9.5% (+8.5% to +10.4%) | +9.5% (+8.6% to +10.3%) | +41.3% |

## Chosen model over `ewma`, by horizon
Loss reduction with a 95% interval from resampling whole days (14 seed-days each). `true_rate` shows the most that could be gained.

| Demand | Horizon | Chosen model | Improvement | 95% interval | true_rate |
|---|---|---|---|---|---|
| w01-stationary (standard) | 15 s | constant | +0.1% | +0.1% to +0.2% | +0.1% |
| w01-stationary (standard) | 30 s | constant | +0.0% | +0.0% to +0.1% | +0.0% |
| w01-stationary (standard) | 60 s | constant | +0.2% | +0.1% to +0.2% | +0.2% |
| w01-stationary (standard) | 120 s | constant | +0.3% | +0.2% to +0.4% | +0.3% |
| w02-seasonal (standard) | 15 s | seasonal_naive | +0.5% | +0.4% to +0.6% | +0.8% |
| w02-seasonal (standard) | 30 s | seasonal_naive | +1.1% | +0.9% to +1.4% | +1.4% |
| w02-seasonal (standard) | 60 s | seasonal_naive | +2.1% | +1.7% to +2.4% | +2.6% |
| w02-seasonal (standard) | 120 s | seasonal_naive | +4.1% | +3.4% to +4.6% | +5.0% |
| w03-scheduled-batches (standard) | 15 s | tree_poisson | +3.3% | +2.1% to +4.3% | +3.9% |
| w03-scheduled-batches (standard) | 30 s | tree_poisson | +5.4% | +3.7% to +6.9% | +5.9% |
| w03-scheduled-batches (standard) | 60 s | tree_poisson | +7.8% | +5.4% to +9.8% | +8.4% |
| w03-scheduled-batches (standard) | 120 s | tree_poisson | +11.3% | +8.2% to +13.8% | +12.1% |
| w04-random-pulses (standard) | 15 s | tree_poisson | +14.5% | +11.8% to +17.1% | +20.9% |
| w04-random-pulses (standard) | 30 s | tree_poisson | +18.9% | +15.9% to +21.6% | +30.6% |
| w04-random-pulses (standard) | 60 s | tree_poisson | +20.8% | +18.1% to +23.6% | +42.8% |
| w04-random-pulses (standard) | 120 s | tree_poisson | +15.9% | +13.7% to +18.3% | +56.1% |
| w05-step-change (standard) | 15 s | ewma | +0.0% | +0.0% to +0.0% | +0.6% |
| w05-step-change (standard) | 30 s | ewma | +0.0% | +0.0% to +0.0% | +1.2% |
| w05-step-change (standard) | 60 s | ewma | +0.0% | +0.0% to +0.0% | +2.5% |
| w05-step-change (standard) | 120 s | ewma | +0.0% | +0.0% to +0.0% | +6.0% |
| w06-clustered-bursts (standard) | 15 s | tree_poisson | +13.5% | +12.5% to +14.4% | +41.4% |
| w06-clustered-bursts (standard) | 30 s | tree_poisson | +14.2% | +13.1% to +15.1% | +53.8% |
| w06-clustered-bursts (standard) | 60 s | tree_poisson | +11.4% | +10.5% to +12.4% | +65.4% |
| w06-clustered-bursts (standard) | 120 s | tree_poisson | +9.3% | +8.3% to +10.1% | +74.3% |
| w07-long-sessions (standard) | 15 s | seasonal_naive | +0.2% | +0.1% to +0.2% | +0.3% |
| w07-long-sessions (standard) | 30 s | seasonal_naive | +0.3% | +0.1% to +0.5% | +0.8% |
| w07-long-sessions (standard) | 60 s | seasonal_naive | +0.7% | +0.4% to +1.0% | +1.4% |
| w07-long-sessions (standard) | 120 s | seasonal_naive | +1.4% | +1.1% to +1.8% | +2.7% |
| w08-mixed-profiles (standard) | 15 s | seasonal_naive | +0.3% | +0.2% to +0.5% | +0.5% |
| w08-mixed-profiles (standard) | 30 s | seasonal_naive | +0.7% | +0.5% to +0.9% | +1.1% |
| w08-mixed-profiles (standard) | 60 s | seasonal_naive | +1.2% | +0.9% to +1.4% | +1.7% |
| w08-mixed-profiles (standard) | 120 s | seasonal_naive | +2.3% | +1.7% to +2.9% | +3.3% |
| w08-mixed-profiles (heavy) | 15 s | seasonal_naive | +0.3% | +0.2% to +0.4% | +0.6% |
| w08-mixed-profiles (heavy) | 30 s | seasonal_naive | +0.6% | +0.3% to +0.8% | +1.0% |
| w08-mixed-profiles (heavy) | 60 s | seasonal_naive | +0.8% | +0.5% to +1.0% | +1.4% |
| w08-mixed-profiles (heavy) | 120 s | seasonal_naive | +1.4% | +0.9% to +1.9% | +2.5% |
| w09-dwell-shift (standard) | 15 s | constant | -0.0% | -0.0% to +0.0% | +0.0% |
| w09-dwell-shift (standard) | 30 s | constant | +0.1% | -0.0% to +0.2% | +0.1% |
| w09-dwell-shift (standard) | 60 s | constant | +0.1% | +0.0% to +0.2% | +0.1% |
| w09-dwell-shift (standard) | 120 s | constant | +0.0% | -0.1% to +0.1% | +0.1% |
| w10-quiet-hours (standard) | 15 s | tree_poisson | +2.0% | +1.9% to +2.2% | +2.5% |
| w10-quiet-hours (standard) | 30 s | tree_poisson | +4.0% | +3.8% to +4.1% | +4.2% |
| w10-quiet-hours (standard) | 60 s | tree_poisson | +6.5% | +6.3% to +6.7% | +7.0% |
| w10-quiet-hours (standard) | 120 s | tree_poisson | +11.2% | +10.9% to +11.5% | +12.0% |
| w11-slow-failing-boots (standard) | 15 s | seasonal_naive | +0.4% | +0.3% to +0.5% | +0.5% |
| w11-slow-failing-boots (standard) | 30 s | seasonal_naive | +0.7% | +0.6% to +0.9% | +0.9% |
| w11-slow-failing-boots (standard) | 60 s | seasonal_naive | +1.3% | +1.0% to +1.5% | +1.6% |
| w11-slow-failing-boots (standard) | 120 s | seasonal_naive | +2.4% | +1.9% to +2.9% | +3.1% |
| w12-capacity-cap (standard) | 15 s | seasonal_naive | +0.8% | +0.6% to +0.9% | +1.0% |
| w12-capacity-cap (standard) | 30 s | seasonal_naive | +1.6% | +1.4% to +1.8% | +1.9% |
| w12-capacity-cap (standard) | 60 s | seasonal_naive | +3.0% | +2.6% to +3.4% | +3.6% |
| w12-capacity-cap (standard) | 120 s | seasonal_naive | +5.9% | +5.2% to +6.6% | +7.1% |
| w13-telemetry-defects (standard) | 15 s | seasonal_naive | +0.4% | +0.3% to +0.6% | +0.5% |
| w13-telemetry-defects (standard) | 30 s | seasonal_naive | +0.8% | +0.7% to +1.0% | +1.1% |
| w13-telemetry-defects (standard) | 60 s | seasonal_naive | +1.7% | +1.4% to +2.1% | +2.1% |
| w13-telemetry-defects (standard) | 120 s | seasonal_naive | +3.2% | +2.6% to +3.8% | +4.0% |
| w14-combined (standard) | 15 s | tree_poisson | +7.8% | +6.9% to +8.5% | +29.2% |
| w14-combined (standard) | 30 s | tree_poisson | +9.5% | +8.5% to +10.4% | +41.3% |
| w14-combined (standard) | 60 s | tree_poisson | +9.3% | +8.3% to +10.2% | +54.0% |
| w14-combined (standard) | 120 s | tree_poisson | +9.1% | +8.2% to +9.9% | +65.0% |

## Coverage of the 95% forecast, 30 seconds ahead
Share of outcomes at or below the forecast; 95% is ideal. Busy means the tenth of moments with the most recent demand.

| Demand | Model | Before calibration | After | Busy, before | Busy, after | 99% forecast, after |
|---|---|---|---|---|---|---|
| w01-stationary (standard) | ewma | 94.7% | 94.7% | 94.8% | 94.8% | 98.9% |
| w01-stationary (standard) | constant | 94.6% | 94.7% | 94.6% | 94.7% | 98.9% |
| w02-seasonal (standard) | ewma | 95.0% | 95.0% | 95.3% | 95.2% | 98.9% |
| w02-seasonal (standard) | seasonal_naive | 94.7% | 94.7% | 94.5% | 94.4% | 98.9% |
| w03-scheduled-batches (standard) | ewma | 95.1% | 95.0% | 95.6% | 95.6% | 99.0% |
| w03-scheduled-batches (standard) | tree_poisson | 95.0% | 95.0% | 95.4% | 95.4% | 99.0% |
| w04-random-pulses (standard) | ewma | 94.8% | 94.7% | 92.9% | 92.9% | 99.0% |
| w04-random-pulses (standard) | tree_poisson | 94.9% | 94.7% | 94.7% | 94.6% | 98.9% |
| w05-step-change (standard) | ewma | 94.2% | 94.9% | 94.8% | 95.4% | 99.1% |
| w06-clustered-bursts (standard) | ewma | 95.1% | 95.1% | 97.7% | 97.7% | 99.0% |
| w06-clustered-bursts (standard) | tree_poisson | 95.4% | 95.1% | 95.5% | 95.3% | 99.1% |
| w07-long-sessions (standard) | ewma | 95.0% | 95.0% | 95.7% | 95.7% | 99.0% |
| w07-long-sessions (standard) | seasonal_naive | 95.1% | 95.0% | 95.4% | 95.4% | 99.0% |
| w08-mixed-profiles (standard) | ewma | 95.1% | 95.0% | 95.3% | 95.3% | 99.1% |
| w08-mixed-profiles (standard) | seasonal_naive | 94.9% | 95.0% | 95.2% | 95.3% | 99.0% |
| w08-mixed-profiles (heavy) | ewma | 95.0% | 94.9% | 94.9% | 94.8% | 98.9% |
| w08-mixed-profiles (heavy) | seasonal_naive | 95.0% | 95.1% | 94.6% | 94.8% | 99.0% |
| w09-dwell-shift (standard) | ewma | 94.9% | 95.0% | 95.0% | 95.1% | 99.0% |
| w09-dwell-shift (standard) | constant | 95.0% | 95.0% | 95.1% | 95.0% | 99.0% |
| w10-quiet-hours (standard) | ewma | 94.9% | 95.0% | 95.5% | 95.5% | 99.0% |
| w10-quiet-hours (standard) | tree_poisson | 94.9% | 95.2% | 94.9% | 95.0% | 99.0% |
| w11-slow-failing-boots (standard) | ewma | 94.9% | 94.9% | 95.2% | 95.2% | 98.9% |
| w11-slow-failing-boots (standard) | seasonal_naive | 94.8% | 94.8% | 94.8% | 94.8% | 98.9% |
| w12-capacity-cap (standard) | ewma | 95.0% | 95.1% | 95.8% | 95.9% | 99.0% |
| w12-capacity-cap (standard) | seasonal_naive | 95.1% | 95.1% | 95.2% | 95.3% | 99.0% |
| w13-telemetry-defects (standard) | ewma | 95.1% | 94.9% | 95.6% | 95.4% | 99.0% |
| w13-telemetry-defects (standard) | seasonal_naive | 95.1% | 95.0% | 95.3% | 95.1% | 99.1% |
| w14-combined (standard) | ewma | 94.9% | 95.2% | 95.1% | 95.2% | 99.0% |
| w14-combined (standard) | tree_poisson | 95.2% | 95.2% | 93.9% | 93.8% | 99.0% |
