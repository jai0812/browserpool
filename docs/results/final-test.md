# Final test on held-out data

Simulated demand and assumed prices. Days 45 to 56, seeds [101, 102, 103, 104, 105, 106, 107, 108, 109, 110]; the unseen family uses seeds [201, 202, 203, 204, 205]. All settings were frozen beforehand.

Changes compare the predictive with the conventional policy in cost above cold start; negative means that the predictive policy was cheaper. Brackets hold 95% confidence intervals from whole seeds, or 98.3% for the primary scenarios. The goal is a saving of 15%.

Equal service means 99% within 1 s. On seeds where both policies cannot be compared there, it means the service that the conventional policy gave as tuned (own level).

## Primary scenarios

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| w03-scheduled-batches | scheduled | 99.30% | predictive_point | 99.28% | -10.1% (-10.6% to -9.6%) | -9.4% (-9.9% to -8.8%) | -1.8% | cheaper |
| w04-random-pulses | target_tracking | 98.54% | predictive_point | 98.59% | -36.6% (-36.8% to -36.5%) | -37.9% (-41.4% to -34.4%); 3 of 10 seeds at own level | -6.3% | cheaper, goal met |
| w14-combined | target_tracking | 99.10% | predictive_quantile | 98.97% | -13.8% (-14.5% to -13.2%) | -10.5% (-11.4% to -9.6%) | -2.3% | cheaper |

## Other scenarios (exploratory)

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| w01-stationary | target_tracking | 99.01% | predictive_point | 99.06% | +0.3% (+0.0% to +0.5%) | -0.7% (-1.0% to -0.5%) | +0.0% | practically the same |
| w02-seasonal | scheduled | 98.98% | predictive_point | 98.88% | -1.1% (-1.5% to -0.6%) | +0.6% (+0.4% to +0.9%) | -0.1% | practically the same |
| w05-step-change | target_tracking | 99.66% | predictive_quantile | 99.48% | -6.4% (-6.6% to -6.3%) | -0.2% (-0.4% to -0.0%); 10 of 10 seeds at own level | -0.6% | cheaper |
| w06-clustered-bursts | target_tracking | 99.05% | predictive_quantile | 99.45% | +4.7% (+3.9% to +5.6%) | -14.2% (-15.2% to -13.2%) | +1.1% | cheaper only at equal service |
| w07-long-sessions | target_tracking | 99.25% | predictive_point | 99.26% | -0.2% (-0.3% to +0.0%) | -0.3% (-0.5% to -0.0%) | -0.0% | practically the same |
| w08-mixed-profiles | target_tracking | 99.06% | predictive_quantile | 99.07% | -0.6% (-1.0% to -0.3%) | -0.9% (-1.3% to -0.5%) | -0.1% | practically the same |
| w09-dwell-shift | scheduled | 99.08% | predictive_quantile | 99.11% | +0.4% (+0.1% to +0.6%) | +0.0% (-0.2% to +0.3%) | +0.0% | practically the same |
| w10-quiet-hours | scheduled | 99.26% | predictive_point | 99.17% | +0.8% (+0.5% to +1.2%) | +2.8% (+2.4% to +3.2%) | +0.1% | dearer |
| w11-slow-failing-boots | target_tracking | 99.02% | predictive_point | 99.06% | +0.1% (-0.1% to +0.3%) | -0.5% (-0.8% to -0.3%) | +0.0% | practically the same |
| w12-capacity-cap | fixed | 36.04% | predictive_point | 36.09% | -74.8% (-74.9% to -74.7%) | n/a | -14.3% | targets out of reach |
| w13-telemetry-defects | target_tracking | 99.03% | predictive_point | 99.09% | +0.2% (+0.0% to +0.3%) | -0.9% (-1.0% to -0.7%) | +0.0% | practically the same |

## Unseen demand family (exploratory)

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| w15-unseen | target_tracking | 99.54% | predictive_quantile | 99.87% | -35.9% (-36.4% to -35.5%) | -18.4% (-19.0% to -17.8%) | -7.7% | cheaper, goal met |

Average over the 13 known scenarios with reachable targets, each counted equally: -4.8% (-4.9% to -4.7%).

## Every policy

| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start | Met targets |
|---|---|---|---|---|---|---|
| w01-stationary | cold | 10.82% | 98.71% | 4492.28 | 0.00 | no |
| w01-stationary | fixed | 99.39% | 100.00% | 5070.91 | 578.62 | yes |
| w01-stationary | reactive | 99.49% | 100.00% | 5235.76 | 743.47 | yes |
| w01-stationary | target_tracking | 99.01% | 100.00% | 5043.57 | 551.28 | yes |
| w01-stationary | scheduled | 99.36% | 100.00% | 5094.77 | 602.49 | yes |
| w01-stationary | predictive_point | 99.06% | 100.00% | 5044.99 | 552.70 | yes |
| w01-stationary | predictive_quantile | 99.09% | 100.00% | 5047.71 | 555.43 | yes |
| w01-stationary | true_rate | 99.09% | 100.00% | 5047.05 | 554.77 | yes |
| w02-seasonal | cold | 10.67% | 98.72% | 3538.25 | 0.00 | no |
| w02-seasonal | fixed | 99.59% | 100.00% | 4361.37 | 823.12 | yes |
| w02-seasonal | reactive | 99.50% | 100.00% | 4181.05 | 642.80 | yes |
| w02-seasonal | target_tracking | 98.82% | 100.00% | 3994.22 | 455.97 | no |
| w02-seasonal | scheduled | 98.98% | 100.00% | 4000.01 | 461.76 | no |
| w02-seasonal | predictive_point | 98.88% | 100.00% | 3995.02 | 456.77 | no |
| w02-seasonal | predictive_quantile | 98.66% | 100.00% | 3988.05 | 449.80 | no |
| w02-seasonal | true_rate | 98.87% | 100.00% | 3993.89 | 455.64 | no |
| w03-scheduled-batches | cold | 13.17% | 98.07% | 2249.39 | 0.00 | no |
| w03-scheduled-batches | fixed | 99.36% | 100.00% | 3131.93 | 882.54 | yes |
| w03-scheduled-batches | reactive | 99.36% | 100.00% | 3142.22 | 892.83 | yes |
| w03-scheduled-batches | target_tracking | 99.37% | 100.00% | 2899.09 | 649.70 | yes |
| w03-scheduled-batches | scheduled | 99.30% | 100.00% | 2729.07 | 479.68 | yes |
| w03-scheduled-batches | predictive_point | 99.28% | 100.00% | 2680.59 | 431.20 | yes |
| w03-scheduled-batches | predictive_quantile | 99.27% | 100.00% | 2680.89 | 431.50 | yes |
| w03-scheduled-batches | true_rate | 99.13% | 100.00% | 2666.51 | 417.12 | yes |
| w04-random-pulses | cold | 10.00% | 98.51% | 4825.37 | 0.00 | no |
| w04-random-pulses | fixed | 98.85% | 99.70% | 7605.73 | 2780.36 | no |
| w04-random-pulses | reactive | 98.51% | 99.70% | 5928.17 | 1102.80 | no |
| w04-random-pulses | target_tracking | 98.54% | 99.70% | 5821.61 | 996.24 | no |
| w04-random-pulses | scheduled | 98.45% | 99.70% | 11021.84 | 6196.47 | no |
| w04-random-pulses | predictive_point | 98.59% | 99.70% | 5456.79 | 631.42 | no |
| w04-random-pulses | predictive_quantile | 98.59% | 99.70% | 5458.12 | 632.75 | no |
| w04-random-pulses | true_rate | 98.84% | 99.70% | 5403.82 | 578.45 | no |
| w05-step-change | cold | 7.46% | 99.45% | 8476.61 | 0.00 | no |
| w05-step-change | fixed | 99.63% | 100.00% | 9381.92 | 905.31 | yes |
| w05-step-change | reactive | 99.75% | 100.00% | 9588.32 | 1111.70 | yes |
| w05-step-change | target_tracking | 99.66% | 100.00% | 9314.73 | 838.12 | yes |
| w05-step-change | scheduled | 100.00% | 100.00% | 9916.55 | 1439.93 | yes |
| w05-step-change | predictive_point | 99.66% | 100.00% | 9314.33 | 837.71 | yes |
| w05-step-change | predictive_quantile | 99.48% | 100.00% | 9260.91 | 784.30 | yes |
| w05-step-change | true_rate | 99.68% | 100.00% | 9314.23 | 837.62 | yes |
| w06-clustered-bursts | cold | 8.48% | 98.98% | 4298.31 | 0.00 | no |
| w06-clustered-bursts | fixed | 99.31% | 100.00% | 6667.36 | 2369.05 | yes |
| w06-clustered-bursts | reactive | 99.15% | 100.00% | 6172.02 | 1873.71 | yes |
| w06-clustered-bursts | target_tracking | 99.05% | 100.00% | 5552.75 | 1254.44 | yes |
| w06-clustered-bursts | scheduled | 97.83% | 100.00% | 6930.63 | 2632.32 | no |
| w06-clustered-bursts | predictive_point | 99.53% | 100.00% | 5644.99 | 1346.69 | yes |
| w06-clustered-bursts | predictive_quantile | 99.45% | 100.00% | 5612.18 | 1313.87 | yes |
| w06-clustered-bursts | true_rate | 99.41% | 100.00% | 4863.05 | 564.74 | yes |
| w07-long-sessions | cold | 13.27% | 98.05% | 3378.82 | 0.00 | no |
| w07-long-sessions | fixed | 99.27% | 100.00% | 3862.98 | 484.16 | yes |
| w07-long-sessions | reactive | 99.26% | 100.00% | 3915.79 | 536.97 | yes |
| w07-long-sessions | target_tracking | 99.25% | 100.00% | 3831.33 | 452.51 | yes |
| w07-long-sessions | scheduled | 99.09% | 100.00% | 3829.67 | 450.85 | yes |
| w07-long-sessions | predictive_point | 99.26% | 100.00% | 3830.60 | 451.78 | yes |
| w07-long-sessions | predictive_quantile | 99.28% | 100.00% | 3832.10 | 453.28 | yes |
| w07-long-sessions | true_rate | 99.14% | 100.00% | 3817.89 | 439.08 | yes |
| w08-mixed-profiles | cold | 11.23% | 97.46% | 5959.20 | 0.00 | no |
| w08-mixed-profiles | fixed | 99.20% | 99.94% | 9321.94 | 3362.74 | yes |
| w08-mixed-profiles | reactive | 99.27% | 99.88% | 8243.53 | 2284.33 | yes |
| w08-mixed-profiles | target_tracking | 99.06% | 99.91% | 7644.31 | 1685.11 | yes |
| w08-mixed-profiles | scheduled | 99.13% | 99.91% | 7684.91 | 1725.72 | yes |
| w08-mixed-profiles | predictive_point | 99.06% | 99.91% | 7635.54 | 1676.35 | yes |
| w08-mixed-profiles | predictive_quantile | 99.07% | 99.91% | 7633.53 | 1674.33 | yes |
| w08-mixed-profiles | true_rate | 99.07% | 99.91% | 7639.73 | 1680.53 | yes |
| w09-dwell-shift | cold | 12.90% | 98.16% | 4058.48 | 0.00 | no |
| w09-dwell-shift | fixed | 99.17% | 100.00% | 4529.65 | 471.17 | yes |
| w09-dwell-shift | reactive | 99.26% | 100.00% | 4643.62 | 585.13 | yes |
| w09-dwell-shift | target_tracking | 99.07% | 100.00% | 4527.97 | 469.49 | yes |
| w09-dwell-shift | scheduled | 99.08% | 100.00% | 4526.19 | 467.71 | yes |
| w09-dwell-shift | predictive_point | 99.14% | 100.00% | 4529.51 | 471.03 | yes |
| w09-dwell-shift | predictive_quantile | 99.11% | 100.00% | 4528.05 | 469.57 | yes |
| w09-dwell-shift | true_rate | 99.17% | 100.00% | 4530.53 | 472.04 | yes |
| w10-quiet-hours | cold | 9.77% | 98.96% | 3966.73 | 0.00 | no |
| w10-quiet-hours | fixed | 99.60% | 100.00% | 4796.19 | 829.46 | yes |
| w10-quiet-hours | reactive | 99.56% | 100.00% | 4644.52 | 677.79 | yes |
| w10-quiet-hours | target_tracking | 99.13% | 100.00% | 4452.39 | 485.67 | yes |
| w10-quiet-hours | scheduled | 99.26% | 100.00% | 4418.83 | 452.11 | yes |
| w10-quiet-hours | predictive_point | 99.17% | 100.00% | 4422.52 | 455.79 | yes |
| w10-quiet-hours | predictive_quantile | 99.30% | 100.00% | 4425.96 | 459.23 | yes |
| w10-quiet-hours | true_rate | 99.29% | 100.00% | 4421.41 | 454.68 | yes |
| w11-slow-failing-boots | cold | 10.52% | 98.48% | 4485.88 | 0.00 | no |
| w11-slow-failing-boots | fixed | 99.42% | 99.99% | 5180.50 | 694.62 | yes |
| w11-slow-failing-boots | reactive | 99.50% | 100.00% | 5249.43 | 763.55 | yes |
| w11-slow-failing-boots | target_tracking | 99.02% | 100.00% | 5048.30 | 562.41 | yes |
| w11-slow-failing-boots | scheduled | 99.04% | 99.99% | 5052.92 | 567.04 | yes |
| w11-slow-failing-boots | predictive_point | 99.06% | 100.00% | 5048.67 | 562.79 | yes |
| w11-slow-failing-boots | predictive_quantile | 99.04% | 100.00% | 5049.55 | 563.67 | yes |
| w11-slow-failing-boots | true_rate | 99.07% | 100.00% | 5049.36 | 563.48 | yes |
| w12-capacity-cap | cold | 4.02% | 82.21% | 7530.90 | 0.00 | no |
| w12-capacity-cap | fixed | 36.04% | 82.64% | 9309.67 | 1778.77 | no |
| w12-capacity-cap | reactive | 34.77% | 82.64% | 8337.25 | 806.34 | no |
| w12-capacity-cap | target_tracking | 36.01% | 82.61% | 7975.01 | 444.11 | no |
| w12-capacity-cap | scheduled | 36.07% | 82.67% | 8011.14 | 480.24 | no |
| w12-capacity-cap | predictive_point | 36.09% | 82.67% | 7979.28 | 448.38 | no |
| w12-capacity-cap | predictive_quantile | 36.04% | 82.63% | 7959.89 | 428.99 | no |
| w12-capacity-cap | true_rate | 36.10% | 82.66% | 8074.54 | 543.64 | no |
| w13-telemetry-defects | cold | 10.41% | 98.79% | 4494.55 | 0.00 | no |
| w13-telemetry-defects | fixed | 99.32% | 100.00% | 5175.02 | 680.47 | yes |
| w13-telemetry-defects | reactive | 99.50% | 100.00% | 5238.93 | 744.39 | yes |
| w13-telemetry-defects | target_tracking | 99.03% | 100.00% | 5037.61 | 543.07 | yes |
| w13-telemetry-defects | scheduled | 99.18% | 100.00% | 5047.63 | 553.09 | yes |
| w13-telemetry-defects | predictive_point | 99.09% | 100.00% | 5038.54 | 544.00 | yes |
| w13-telemetry-defects | predictive_quantile | 99.06% | 100.00% | 5040.46 | 545.92 | yes |
| w13-telemetry-defects | true_rate | 99.09% | 100.00% | 5038.92 | 544.37 | yes |
| w14-combined | cold | 10.23% | 98.47% | 3835.81 | 0.00 | no |
| w14-combined | fixed | 99.51% | 100.00% | 5965.46 | 2129.66 | yes |
| w14-combined | reactive | 98.98% | 100.00% | 4795.33 | 959.52 | no |
| w14-combined | target_tracking | 99.10% | 100.00% | 4605.44 | 769.63 | yes |
| w14-combined | scheduled | 98.70% | 99.99% | 5772.61 | 1936.80 | no |
| w14-combined | predictive_point | 99.15% | 100.00% | 4526.82 | 691.02 | yes |
| w14-combined | predictive_quantile | 98.97% | 100.00% | 4499.03 | 663.22 | no |
| w14-combined | true_rate | 99.16% | 100.00% | 4310.67 | 474.86 | yes |
| w15-unseen | cold | 9.39% | 98.95% | 2365.94 | 0.00 | no |
| w15-unseen | fixed | 99.96% | 100.00% | 3754.51 | 1388.57 | yes |
| w15-unseen | reactive | 99.54% | 100.00% | 3102.21 | 736.27 | yes |
| w15-unseen | target_tracking | 99.54% | 100.00% | 3011.56 | 645.62 | yes |
| w15-unseen | scheduled | 99.78% | 100.00% | 3268.80 | 902.86 | yes |
| w15-unseen | predictive_point | 99.99% | 100.00% | 3006.50 | 640.55 | yes |
| w15-unseen | predictive_quantile | 99.87% | 100.00% | 2779.51 | 413.57 | yes |
| w15-unseen | true_rate | 99.55% | 100.00% | 2667.15 | 301.21 | yes |
