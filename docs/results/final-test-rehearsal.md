# Rehearsal of the final test (not evidence: this data was used before)

Simulated demand and assumed prices. Days 34 to 45, seeds [31, 37, 41, 43]; the unseen family uses seeds [31, 37, 41, 43]. All settings were frozen beforehand.

Changes compare the predictive with the conventional policy in cost above cold start; negative means that the predictive policy was cheaper. Brackets hold 95% confidence intervals from whole seeds, or 98.3% for the primary scenarios. The goal is a saving of 15%.

Equal service means 99% within 1 s. On seeds where both policies cannot be compared there, it means the service that the conventional policy gave as tuned (own level).

## Primary scenarios

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| w03-scheduled-batches | scheduled | 99.30% | predictive_point | 99.27% | -11.1% (-12.8% to -9.3%) | -10.3% (-11.8% to -8.9%) | -2.0% | cheaper |
| w04-random-pulses | target_tracking | 98.63% | predictive_point | 98.72% | -36.6% (-37.0% to -36.3%) | -39.3% (-44.8% to -33.8%); 1 of 4 seeds at own level | -6.3% | cheaper, goal met |
| w14-combined | target_tracking | 99.10% | predictive_quantile | 98.99% | -13.5% (-15.5% to -11.6%) | -10.7% (-11.5% to -9.8%) | -2.2% | cheaper |

## Other scenarios (exploratory)

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| w01-stationary | target_tracking | 99.02% | predictive_point | 99.09% | +0.4% (+0.1% to +0.8%) | -1.1% (-1.6% to -0.5%) | +0.0% | practically the same |
| w02-seasonal | scheduled | 99.06% | predictive_point | 98.97% | -1.3% (-3.0% to +0.4%) | +0.4% (-0.3% to +1.1%) | -0.1% | no clear difference |
| w05-step-change | target_tracking | 99.67% | predictive_quantile | 99.54% | -4.1% (-4.5% to -3.8%) | +0.5% (+0.3% to +0.7%); 4 of 4 seeds at own level | -0.4% | cheaper only as tuned |
| w06-clustered-bursts | target_tracking | 99.08% | predictive_quantile | 99.46% | +4.3% (+1.0% to +7.7%) | -14.0% (-15.4% to -12.6%) | +1.0% | cheaper only at equal service |
| w07-long-sessions | target_tracking | 99.26% | predictive_point | 99.27% | -0.2% (-0.3% to -0.2%) | -0.3% (-0.8% to +0.2%) | -0.0% | practically the same |
| w08-mixed-profiles | target_tracking | 99.05% | predictive_quantile | 99.07% | -0.4% (-1.2% to +0.4%) | -1.0% (-1.4% to -0.6%) | -0.1% | practically the same |
| w09-dwell-shift | scheduled | 99.08% | predictive_quantile | 99.10% | +0.3% (+0.0% to +0.5%) | -0.0% (-1.0% to +1.0%) | +0.0% | practically the same |
| w10-quiet-hours | scheduled | 99.27% | predictive_point | 99.17% | +1.0% (+0.4% to +1.5%) | +3.1% (+2.7% to +3.5%) | +0.1% | dearer |
| w11-slow-failing-boots | target_tracking | 99.06% | predictive_point | 99.07% | +0.0% (-0.3% to +0.3%) | -0.3% (-0.8% to +0.2%) | +0.0% | practically the same |
| w12-capacity-cap | fixed | 36.31% | predictive_point | 36.31% | -74.5% (-74.7% to -74.2%) | n/a | -14.1% | targets out of reach |
| w13-telemetry-defects | target_tracking | 99.05% | predictive_point | 99.11% | -0.1% (-0.2% to +0.1%) | -1.3% (-1.9% to -0.8%) | -0.0% | practically the same |

## Unseen demand family (exploratory)

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| x03-falling-demand | target_tracking | 100.00% | predictive_quantile | 99.91% | -38.8% (-39.0% to -38.6%) | -4.5% (-5.0% to -4.0%) | -9.4% | cheaper |

Average over the 13 known scenarios with reachable targets, each counted equally: -4.7% (-4.9% to -4.5%).

## Every policy

| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start | Met targets |
|---|---|---|---|---|---|---|
| w01-stationary | cold | 10.88% | 98.68% | 1795.93 | 0.00 | no |
| w01-stationary | fixed | 99.41% | 100.00% | 2027.67 | 231.74 | yes |
| w01-stationary | reactive | 99.48% | 100.00% | 2092.99 | 297.06 | yes |
| w01-stationary | target_tracking | 99.02% | 100.00% | 2016.47 | 220.54 | yes |
| w01-stationary | scheduled | 99.41% | 100.00% | 2039.28 | 243.35 | yes |
| w01-stationary | predictive_point | 99.09% | 100.00% | 2017.44 | 221.51 | yes |
| w01-stationary | predictive_quantile | 99.10% | 100.00% | 2018.07 | 222.14 | yes |
| w01-stationary | true_rate | 99.11% | 100.00% | 2017.95 | 222.02 | yes |
| w02-seasonal | cold | 10.53% | 98.76% | 1491.44 | 0.00 | no |
| w02-seasonal | fixed | 99.57% | 100.00% | 1817.00 | 325.55 | yes |
| w02-seasonal | reactive | 99.52% | 100.00% | 1755.02 | 263.57 | yes |
| w02-seasonal | target_tracking | 98.90% | 100.00% | 1679.53 | 188.09 | no |
| w02-seasonal | scheduled | 99.06% | 100.00% | 1682.17 | 190.72 | yes |
| w02-seasonal | predictive_point | 98.97% | 100.00% | 1679.72 | 188.28 | no |
| w02-seasonal | predictive_quantile | 98.79% | 99.99% | 1677.69 | 186.24 | no |
| w02-seasonal | true_rate | 98.97% | 100.00% | 1679.82 | 188.37 | no |
| w03-scheduled-batches | cold | 13.14% | 98.06% | 902.19 | 0.00 | no |
| w03-scheduled-batches | fixed | 99.28% | 100.00% | 1255.43 | 353.24 | yes |
| w03-scheduled-batches | reactive | 99.28% | 100.00% | 1260.61 | 358.42 | yes |
| w03-scheduled-batches | target_tracking | 99.28% | 100.00% | 1162.48 | 260.29 | yes |
| w03-scheduled-batches | scheduled | 99.30% | 100.00% | 1096.66 | 194.47 | yes |
| w03-scheduled-batches | predictive_point | 99.27% | 100.00% | 1075.14 | 172.95 | yes |
| w03-scheduled-batches | predictive_quantile | 99.26% | 100.00% | 1075.14 | 172.95 | yes |
| w03-scheduled-batches | true_rate | 99.13% | 100.00% | 1069.35 | 167.16 | yes |
| w04-random-pulses | cold | 10.06% | 98.60% | 1933.85 | 0.00 | no |
| w04-random-pulses | fixed | 98.97% | 99.80% | 3045.62 | 1111.77 | no |
| w04-random-pulses | reactive | 98.65% | 99.80% | 2375.48 | 441.62 | no |
| w04-random-pulses | target_tracking | 98.63% | 99.80% | 2332.35 | 398.49 | no |
| w04-random-pulses | scheduled | 98.51% | 99.80% | 4466.10 | 2532.25 | no |
| w04-random-pulses | predictive_point | 98.72% | 99.80% | 2186.42 | 252.57 | no |
| w04-random-pulses | predictive_quantile | 98.72% | 99.80% | 2187.07 | 253.22 | no |
| w04-random-pulses | true_rate | 98.92% | 99.80% | 2165.17 | 231.32 | no |
| w05-step-change | cold | 7.47% | 99.45% | 3395.99 | 0.00 | no |
| w05-step-change | fixed | 99.63% | 100.00% | 3757.82 | 361.82 | yes |
| w05-step-change | reactive | 99.75% | 100.00% | 3840.66 | 444.67 | yes |
| w05-step-change | target_tracking | 99.67% | 100.00% | 3731.61 | 335.62 | yes |
| w05-step-change | scheduled | 99.85% | 100.00% | 3890.76 | 494.76 | yes |
| w05-step-change | predictive_point | 99.66% | 100.00% | 3732.32 | 336.32 | yes |
| w05-step-change | predictive_quantile | 99.54% | 100.00% | 3717.74 | 321.74 | yes |
| w05-step-change | true_rate | 99.68% | 100.00% | 3731.42 | 335.42 | yes |
| w06-clustered-bursts | cold | 8.48% | 98.99% | 1737.34 | 0.00 | no |
| w06-clustered-bursts | fixed | 99.32% | 100.00% | 2684.30 | 946.96 | yes |
| w06-clustered-bursts | reactive | 99.16% | 100.00% | 2495.86 | 758.52 | yes |
| w06-clustered-bursts | target_tracking | 99.08% | 100.00% | 2241.80 | 504.47 | yes |
| w06-clustered-bursts | scheduled | 98.35% | 100.00% | 2818.41 | 1081.08 | no |
| w06-clustered-bursts | predictive_point | 99.52% | 100.00% | 2278.35 | 541.01 | yes |
| w06-clustered-bursts | predictive_quantile | 99.46% | 100.00% | 2263.76 | 526.42 | yes |
| w06-clustered-bursts | true_rate | 99.44% | 100.00% | 1964.77 | 227.43 | yes |
| w07-long-sessions | cold | 13.26% | 98.06% | 1356.59 | 0.00 | no |
| w07-long-sessions | fixed | 99.26% | 100.00% | 1550.31 | 193.73 | yes |
| w07-long-sessions | reactive | 99.29% | 100.00% | 1571.73 | 215.14 | yes |
| w07-long-sessions | target_tracking | 99.26% | 100.00% | 1537.80 | 181.21 | yes |
| w07-long-sessions | scheduled | 99.10% | 100.00% | 1537.48 | 180.89 | yes |
| w07-long-sessions | predictive_point | 99.27% | 100.00% | 1537.37 | 180.78 | yes |
| w07-long-sessions | predictive_quantile | 99.27% | 100.00% | 1537.88 | 181.29 | yes |
| w07-long-sessions | true_rate | 99.14% | 100.00% | 1532.55 | 175.96 | yes |
| w08-mixed-profiles | cold | 11.24% | 97.46% | 2388.95 | 0.00 | no |
| w08-mixed-profiles | fixed | 99.21% | 99.94% | 3734.29 | 1345.34 | yes |
| w08-mixed-profiles | reactive | 99.27% | 99.87% | 3299.50 | 910.55 | yes |
| w08-mixed-profiles | target_tracking | 99.05% | 99.90% | 3065.17 | 676.22 | yes |
| w08-mixed-profiles | scheduled | 99.11% | 99.90% | 3076.74 | 687.80 | yes |
| w08-mixed-profiles | predictive_point | 99.06% | 99.90% | 3060.95 | 672.00 | yes |
| w08-mixed-profiles | predictive_quantile | 99.07% | 99.90% | 3062.67 | 673.72 | yes |
| w08-mixed-profiles | true_rate | 99.06% | 99.91% | 3063.34 | 674.39 | yes |
| w09-dwell-shift | cold | 12.89% | 98.16% | 1625.77 | 0.00 | no |
| w09-dwell-shift | fixed | 99.16% | 100.00% | 1814.08 | 188.31 | yes |
| w09-dwell-shift | reactive | 99.25% | 100.00% | 1860.86 | 235.10 | yes |
| w09-dwell-shift | target_tracking | 99.06% | 100.00% | 1813.52 | 187.76 | yes |
| w09-dwell-shift | scheduled | 99.08% | 100.00% | 1813.04 | 187.27 | yes |
| w09-dwell-shift | predictive_point | 99.12% | 100.00% | 1814.05 | 188.28 | yes |
| w09-dwell-shift | predictive_quantile | 99.10% | 100.00% | 1813.57 | 187.81 | yes |
| w09-dwell-shift | true_rate | 99.16% | 100.00% | 1814.47 | 188.70 | yes |
| w10-quiet-hours | cold | 9.83% | 98.94% | 1589.61 | 0.00 | no |
| w10-quiet-hours | fixed | 99.61% | 100.00% | 1920.97 | 331.35 | yes |
| w10-quiet-hours | reactive | 99.55% | 100.00% | 1862.67 | 273.06 | yes |
| w10-quiet-hours | target_tracking | 99.14% | 100.00% | 1784.33 | 194.71 | yes |
| w10-quiet-hours | scheduled | 99.27% | 100.00% | 1771.18 | 181.57 | yes |
| w10-quiet-hours | predictive_point | 99.17% | 100.00% | 1772.91 | 183.30 | yes |
| w10-quiet-hours | predictive_quantile | 99.27% | 100.00% | 1773.91 | 184.30 | yes |
| w10-quiet-hours | true_rate | 99.29% | 100.00% | 1772.43 | 182.82 | yes |
| w11-slow-failing-boots | cold | 10.55% | 98.76% | 1799.47 | 0.00 | no |
| w11-slow-failing-boots | fixed | 99.53% | 100.00% | 2072.28 | 272.82 | yes |
| w11-slow-failing-boots | reactive | 99.49% | 100.00% | 2097.24 | 297.78 | yes |
| w11-slow-failing-boots | target_tracking | 99.06% | 100.00% | 2018.38 | 218.91 | yes |
| w11-slow-failing-boots | scheduled | 99.21% | 100.00% | 2021.94 | 222.47 | yes |
| w11-slow-failing-boots | predictive_point | 99.07% | 100.00% | 2018.43 | 218.96 | yes |
| w11-slow-failing-boots | predictive_quantile | 99.06% | 100.00% | 2018.59 | 219.12 | yes |
| w11-slow-failing-boots | true_rate | 99.09% | 100.00% | 2018.53 | 219.06 | yes |
| w12-capacity-cap | cold | 4.09% | 82.34% | 3025.21 | 0.00 | no |
| w12-capacity-cap | fixed | 36.31% | 82.78% | 3730.41 | 705.20 | no |
| w12-capacity-cap | reactive | 35.07% | 82.73% | 3344.63 | 319.42 | no |
| w12-capacity-cap | target_tracking | 36.35% | 82.78% | 3203.57 | 178.36 | no |
| w12-capacity-cap | scheduled | 36.36% | 82.83% | 3217.70 | 192.49 | no |
| w12-capacity-cap | predictive_point | 36.31% | 82.79% | 3205.20 | 180.00 | no |
| w12-capacity-cap | predictive_quantile | 36.34% | 82.78% | 3196.79 | 171.58 | no |
| w12-capacity-cap | true_rate | 36.30% | 82.81% | 3243.29 | 218.08 | no |
| w13-telemetry-defects | cold | 10.40% | 98.81% | 1801.41 | 0.00 | no |
| w13-telemetry-defects | fixed | 99.34% | 100.00% | 2073.28 | 271.87 | yes |
| w13-telemetry-defects | reactive | 99.52% | 100.00% | 2098.33 | 296.92 | yes |
| w13-telemetry-defects | target_tracking | 99.05% | 100.00% | 2018.61 | 217.20 | yes |
| w13-telemetry-defects | scheduled | 99.21% | 100.00% | 2022.36 | 220.95 | yes |
| w13-telemetry-defects | predictive_point | 99.11% | 100.00% | 2018.46 | 217.05 | yes |
| w13-telemetry-defects | predictive_quantile | 99.09% | 100.00% | 2019.51 | 218.10 | yes |
| w13-telemetry-defects | true_rate | 99.11% | 100.00% | 2018.67 | 217.26 | yes |
| w14-combined | cold | 10.20% | 98.71% | 1598.31 | 0.00 | no |
| w14-combined | fixed | 99.57% | 100.00% | 2444.92 | 846.62 | yes |
| w14-combined | reactive | 98.96% | 100.00% | 1989.58 | 391.27 | no |
| w14-combined | target_tracking | 99.10% | 100.00% | 1908.46 | 310.15 | yes |
| w14-combined | scheduled | 98.75% | 100.00% | 2402.69 | 804.38 | no |
| w14-combined | predictive_point | 99.15% | 100.00% | 1876.83 | 278.53 | yes |
| w14-combined | predictive_quantile | 98.99% | 100.00% | 1866.48 | 268.18 | no |
| w14-combined | true_rate | 99.23% | 100.00% | 1788.61 | 190.30 | yes |
| x03-falling-demand | cold | 11.70% | 98.49% | 1435.94 | 0.00 | no |
| x03-falling-demand | fixed | 100.00% | 100.00% | 2570.11 | 1134.17 | yes |
| x03-falling-demand | reactive | 99.97% | 100.00% | 1909.35 | 473.41 | yes |
| x03-falling-demand | target_tracking | 100.00% | 100.00% | 1892.62 | 456.68 | yes |
| x03-falling-demand | scheduled | 100.00% | 100.00% | 2174.36 | 738.42 | yes |
| x03-falling-demand | predictive_point | 100.00% | 100.00% | 1889.33 | 453.39 | yes |
| x03-falling-demand | predictive_quantile | 99.91% | 100.00% | 1715.39 | 279.45 | yes |
| x03-falling-demand | true_rate | 99.35% | 100.00% | 1646.91 | 210.97 | yes |
