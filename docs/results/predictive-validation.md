# predictive-validation

Simulated demand and assumed prices. Tuned on seeds [11, 17, 23], evaluated on seeds [31, 37, 41, 43], days 28 to 32.
Targets: 99.0% ready within 1 s and 99.5% by the deadline.

| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start | Idle hours | Launches | Met targets in tuning | Met targets here |
|---|---|---|---|---|---|---|---|---|---|
| w01-stationary | cold | 10.79% | 98.70% | 654.61 | 0.00 | 2.5 | 274843 | no | no |
| w01-stationary | fixed | 99.40% | 100.00% | 738.65 | 84.04 | 1889.1 | 278443 | yes | yes |
| w01-stationary | reactive | 99.50% | 100.00% | 763.40 | 108.79 | 2507.7 | 278450 | yes | yes |
| w01-stationary | target_tracking | 99.01% | 100.00% | 734.74 | 80.13 | 1791.5 | 278441 | yes | yes |
| w01-stationary | scheduled | 99.50% | 100.00% | 744.74 | 90.13 | 2041.2 | 278445 | yes | yes |
| w01-stationary | predictive_point | 99.09% | 100.00% | 734.93 | 80.32 | 1796.1 | 278441 | yes | yes |
| w01-stationary | predictive_quantile | 99.12% | 100.00% | 735.42 | 80.81 | 1808.5 | 278441 | yes | yes |
| w01-stationary | true_rate | 99.09% | 100.00% | 735.02 | 80.41 | 1799.0 | 278421 | yes | yes |
| w02-seasonal | cold | 9.95% | 98.91% | 638.30 | 0.00 | 3.3 | 268170 | no | no |
| w02-seasonal | fixed | 99.49% | 100.00% | 752.50 | 114.20 | 2676.6 | 271166 | yes | yes |
| w02-seasonal | reactive | 99.58% | 100.00% | 744.74 | 106.44 | 2482.5 | 271171 | yes | yes |
| w02-seasonal | target_tracking | 99.06% | 100.00% | 714.65 | 76.35 | 1730.6 | 271156 | yes | yes |
| w02-seasonal | scheduled | 99.10% | 100.00% | 714.15 | 75.84 | 1718.0 | 271157 | yes | yes |
| w02-seasonal | predictive_point | 99.11% | 100.00% | 714.68 | 76.38 | 1731.4 | 271155 | yes | yes |
| w02-seasonal | predictive_quantile | 99.03% | 100.00% | 714.74 | 76.43 | 1732.7 | 271155 | yes | yes |
| w02-seasonal | true_rate | 99.12% | 100.00% | 714.86 | 76.56 | 1736.4 | 271132 | yes | yes |
| w03-scheduled-batches | cold | 13.04% | 98.10% | 328.26 | 0.00 | 5.0 | 137901 | no | no |
| w03-scheduled-batches | fixed | 99.03% | 100.00% | 456.52 | 128.26 | 3055.1 | 140554 | yes | yes |
| w03-scheduled-batches | reactive | 99.05% | 100.00% | 460.45 | 132.19 | 3153.2 | 140561 | yes | yes |
| w03-scheduled-batches | target_tracking | 99.05% | 100.00% | 422.77 | 94.51 | 2210.6 | 140582 | yes | yes |
| w03-scheduled-batches | scheduled | 99.23% | 100.00% | 400.58 | 72.32 | 1642.2 | 141112 | yes | yes |
| w03-scheduled-batches | predictive_point | 99.26% | 100.00% | 390.84 | 62.58 | 1413.4 | 140542 | yes | yes |
| w03-scheduled-batches | predictive_quantile | 99.28% | 100.00% | 391.31 | 63.05 | 1425.1 | 140544 | yes | yes |
| w03-scheduled-batches | true_rate | 99.14% | 100.00% | 388.71 | 60.45 | 1360.4 | 140531 | yes | yes |
| w04-random-pulses | cold | 10.07% | 98.78% | 699.34 | 0.00 | 2.4 | 294468 | no | no |
| w04-random-pulses | fixed | 99.34% | 100.00% | 1103.85 | 404.51 | 9896.3 | 298214 | yes | yes |
| w04-random-pulses | reactive | 98.94% | 100.00% | 859.59 | 160.25 | 3778.2 | 298667 | yes | no |
| w04-random-pulses | target_tracking | 98.96% | 100.00% | 844.12 | 144.78 | 3396.9 | 298451 | yes | no |
| w04-random-pulses | scheduled | 99.10% | 100.00% | 1725.08 | 1025.74 | 23998.3 | 353239 | yes | yes |
| w04-random-pulses | predictive_point | 99.04% | 100.00% | 791.23 | 91.89 | 2082.5 | 298149 | yes | yes |
| w04-random-pulses | predictive_quantile | 99.05% | 100.00% | 791.54 | 92.20 | 2090.2 | 298153 | yes | yes |
| w04-random-pulses | true_rate | 99.16% | 100.00% | 783.19 | 83.85 | 1882.7 | 298108 | yes | yes |
| w05-step-change | cold | 8.78% | 99.14% | 859.85 | 0.00 | 2.3 | 361049 | no | no |
| w05-step-change | fixed | 99.77% | 100.00% | 1009.68 | 149.83 | 3560.6 | 364210 | yes | yes |
| w05-step-change | reactive | 99.63% | 100.00% | 985.71 | 125.86 | 2961.0 | 364221 | yes | yes |
| w05-step-change | target_tracking | 99.33% | 100.00% | 953.04 | 93.19 | 2144.6 | 364210 | yes | yes |
| w05-step-change | scheduled | 99.10% | 100.00% | 976.16 | 116.31 | 2722.8 | 364202 | yes | yes |
| w05-step-change | predictive_point | 99.34% | 100.00% | 953.27 | 93.42 | 2150.4 | 364209 | yes | yes |
| w05-step-change | predictive_quantile | 99.05% | 100.00% | 950.24 | 90.39 | 2074.8 | 364206 | yes | yes |
| w05-step-change | true_rate | 99.38% | 100.00% | 953.42 | 93.57 | 2155.0 | 364174 | yes | yes |
| w06-clustered-bursts | cold | 8.39% | 98.98% | 626.26 | 0.00 | 4.4 | 262737 | no | no |
| w06-clustered-bursts | fixed | 99.30% | 100.00% | 971.08 | 344.81 | 8454.4 | 265602 | yes | yes |
| w06-clustered-bursts | reactive | 99.19% | 100.00% | 903.08 | 276.81 | 6741.1 | 266114 | yes | yes |
| w06-clustered-bursts | target_tracking | 99.06% | 100.00% | 808.87 | 182.61 | 4362.5 | 267019 | yes | yes |
| w06-clustered-bursts | scheduled | 99.20% | 100.00% | 1045.80 | 419.53 | 10273.0 | 267510 | yes | yes |
| w06-clustered-bursts | predictive_point | 99.52% | 100.00% | 822.56 | 196.29 | 4651.4 | 269075 | yes | yes |
| w06-clustered-bursts | predictive_quantile | 99.45% | 100.00% | 817.15 | 190.89 | 4466.2 | 271001 | yes | yes |
| w06-clustered-bursts | true_rate | 99.41% | 100.00% | 708.61 | 82.34 | 1894.7 | 265527 | yes | yes |
| w07-long-sessions | cold | 13.31% | 98.06% | 492.51 | 0.00 | 5.3 | 136255 | no | no |
| w07-long-sessions | fixed | 99.28% | 100.00% | 563.09 | 70.58 | 1522.1 | 138924 | yes | yes |
| w07-long-sessions | reactive | 99.26% | 100.00% | 570.78 | 78.27 | 1714.1 | 138933 | yes | yes |
| w07-long-sessions | target_tracking | 99.27% | 100.00% | 558.49 | 65.98 | 1406.9 | 138928 | yes | yes |
| w07-long-sessions | scheduled | 99.24% | 100.00% | 559.62 | 67.11 | 1435.2 | 138926 | yes | yes |
| w07-long-sessions | predictive_point | 99.29% | 100.00% | 558.56 | 66.05 | 1408.6 | 138925 | yes | yes |
| w07-long-sessions | predictive_quantile | 99.30% | 100.00% | 558.86 | 66.35 | 1416.3 | 138925 | yes | yes |
| w07-long-sessions | true_rate | 99.14% | 100.00% | 556.41 | 63.90 | 1355.2 | 138915 | yes | yes |
| w08-mixed-profiles | cold | 11.13% | 97.49% | 865.66 | 0.00 | 24.3 | 271017 | no | no |
| w08-mixed-profiles | fixed | 99.22% | 99.94% | 1356.06 | 490.40 | 4418.4 | 277852 | yes | yes |
| w08-mixed-profiles | reactive | 99.25% | 99.88% | 1199.98 | 334.32 | 3865.2 | 277617 | yes | yes |
| w08-mixed-profiles | target_tracking | 99.05% | 99.91% | 1111.44 | 245.78 | 2764.5 | 277685 | yes | yes |
| w08-mixed-profiles | scheduled | 99.08% | 99.92% | 1114.50 | 248.84 | 2828.9 | 277684 | yes | yes |
| w08-mixed-profiles | predictive_point | 99.06% | 99.91% | 1110.28 | 244.62 | 2752.4 | 277665 | yes | yes |
| w08-mixed-profiles | predictive_quantile | 99.09% | 99.91% | 1111.01 | 245.35 | 2791.9 | 277659 | yes | yes |
| w08-mixed-profiles | true_rate | 99.10% | 99.91% | 1111.18 | 245.52 | 2762.0 | 277652 | yes | yes |
| w09-dwell-shift | cold | 12.95% | 98.17% | 474.34 | 0.00 | 4.5 | 163669 | no | no |
| w09-dwell-shift | fixed | 99.17% | 100.00% | 540.73 | 66.39 | 1443.0 | 166670 | yes | yes |
| w09-dwell-shift | reactive | 99.28% | 100.00% | 558.05 | 83.71 | 1875.9 | 166676 | yes | yes |
| w09-dwell-shift | target_tracking | 99.08% | 100.00% | 540.49 | 66.15 | 1437.0 | 166670 | yes | yes |
| w09-dwell-shift | scheduled | 99.11% | 100.00% | 540.35 | 66.01 | 1433.7 | 166670 | yes | yes |
| w09-dwell-shift | predictive_point | 99.15% | 100.00% | 540.81 | 66.47 | 1445.0 | 166670 | yes | yes |
| w09-dwell-shift | predictive_quantile | 99.12% | 100.00% | 540.47 | 66.13 | 1436.7 | 166670 | yes | yes |
| w09-dwell-shift | true_rate | 99.17% | 100.00% | 540.87 | 66.53 | 1446.9 | 166661 | yes | yes |
| w10-quiet-hours | cold | 9.71% | 98.96% | 576.36 | 0.00 | 1.6 | 241937 | no | no |
| w10-quiet-hours | fixed | 99.62% | 100.00% | 696.98 | 120.62 | 2732.1 | 249612 | yes | yes |
| w10-quiet-hours | reactive | 99.54% | 100.00% | 673.17 | 96.81 | 2237.4 | 245738 | yes | yes |
| w10-quiet-hours | target_tracking | 99.12% | 100.00% | 646.85 | 70.49 | 1594.2 | 245168 | yes | yes |
| w10-quiet-hours | scheduled | 99.26% | 100.00% | 641.70 | 65.34 | 1480.6 | 244586 | yes | yes |
| w10-quiet-hours | predictive_point | 99.19% | 100.00% | 642.87 | 66.51 | 1509.0 | 244617 | yes | yes |
| w10-quiet-hours | predictive_quantile | 99.29% | 100.00% | 643.13 | 66.77 | 1516.4 | 244578 | yes | yes |
| w10-quiet-hours | true_rate | 99.28% | 100.00% | 642.49 | 66.13 | 1501.2 | 244549 | yes | yes |
| w11-slow-failing-boots | cold | 10.56% | 98.75% | 653.87 | 0.00 | 2.7 | 274443 | no | no |
| w11-slow-failing-boots | fixed | 99.52% | 100.00% | 753.01 | 99.14 | 2274.1 | 277933 | yes | yes |
| w11-slow-failing-boots | reactive | 99.50% | 100.00% | 762.05 | 108.18 | 2500.0 | 277938 | yes | yes |
| w11-slow-failing-boots | target_tracking | 99.06% | 100.00% | 733.28 | 79.41 | 1781.0 | 277931 | yes | yes |
| w11-slow-failing-boots | scheduled | 99.18% | 100.00% | 734.21 | 80.34 | 1804.1 | 277931 | yes | yes |
| w11-slow-failing-boots | predictive_point | 99.06% | 100.00% | 733.26 | 79.40 | 1780.6 | 277930 | yes | yes |
| w11-slow-failing-boots | predictive_quantile | 99.05% | 100.00% | 733.16 | 79.29 | 1777.9 | 277930 | yes | yes |
| w11-slow-failing-boots | true_rate | 99.09% | 100.00% | 733.35 | 79.49 | 1783.3 | 277911 | yes | yes |
| w12-capacity-cap | cold | 4.08% | 81.97% | 1097.92 | 0.00 | 1.8 | 464615 | no | no |
| w12-capacity-cap | fixed | 35.72% | 82.35% | 1354.44 | 256.53 | 6277.0 | 466836 | no | no |
| w12-capacity-cap | reactive | 34.62% | 82.42% | 1214.64 | 116.73 | 2786.4 | 466993 | no | no |
| w12-capacity-cap | target_tracking | 35.71% | 82.36% | 1161.95 | 64.04 | 1466.9 | 466739 | no | no |
| w12-capacity-cap | scheduled | 35.68% | 82.33% | 1166.44 | 68.53 | 1578.9 | 466696 | no | no |
| w12-capacity-cap | predictive_point | 35.72% | 82.33% | 1162.14 | 64.22 | 1472.9 | 466653 | no | no |
| w12-capacity-cap | predictive_quantile | 35.74% | 82.37% | 1159.31 | 61.39 | 1402.2 | 466702 | no | no |
| w12-capacity-cap | true_rate | 35.66% | 82.42% | 1176.22 | 78.31 | 1814.2 | 467077 | no | no |
| w13-telemetry-defects | cold | 10.49% | 98.79% | 654.11 | 0.00 | 2.6 | 274555 | no | no |
| w13-telemetry-defects | fixed | 99.31% | 100.00% | 753.03 | 98.92 | 2275.5 | 277918 | yes | yes |
| w13-telemetry-defects | reactive | 99.49% | 100.00% | 761.95 | 107.84 | 2498.3 | 277926 | yes | yes |
| w13-telemetry-defects | target_tracking | 99.01% | 100.00% | 733.04 | 78.93 | 1775.7 | 277917 | yes | yes |
| w13-telemetry-defects | scheduled | 99.17% | 100.00% | 734.11 | 80.00 | 1802.4 | 277917 | yes | yes |
| w13-telemetry-defects | predictive_point | 99.07% | 100.00% | 732.95 | 78.85 | 1773.6 | 277916 | yes | yes |
| w13-telemetry-defects | predictive_quantile | 99.06% | 100.00% | 733.35 | 79.24 | 1783.6 | 277915 | yes | yes |
| w13-telemetry-defects | true_rate | 99.08% | 100.00% | 733.04 | 78.93 | 1776.4 | 277890 | yes | yes |
| w14-combined | cold | 10.13% | 98.71% | 620.17 | 0.00 | 4.5 | 207084 | no | no |
| w14-combined | fixed | 99.43% | 100.00% | 926.66 | 306.49 | 7461.5 | 209937 | yes | yes |
| w14-combined | reactive | 99.07% | 100.00% | 770.76 | 150.59 | 3566.9 | 209829 | yes | yes |
| w14-combined | target_tracking | 99.09% | 100.00% | 737.66 | 117.49 | 2732.9 | 210085 | yes | yes |
| w14-combined | scheduled | 99.41% | 100.00% | 957.92 | 337.75 | 8222.1 | 210743 | yes | yes |
| w14-combined | predictive_point | 99.17% | 100.00% | 725.93 | 105.76 | 2435.3 | 210244 | yes | yes |
| w14-combined | predictive_quantile | 99.02% | 100.00% | 722.27 | 102.10 | 2338.2 | 210466 | yes | yes |
| w14-combined | true_rate | 99.29% | 100.00% | 692.65 | 72.48 | 1615.7 | 209774 | yes | yes |

## Best conventional against best predictive policy

Each is the cheapest that met the targets on the tuning seeds. The change is in cost above cold start; negative means that the predictive policy was cheaper.

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change above cold start | Change by seed | Change in total cost |
|---|---|---|---|---|---|---|---|
| w01-stationary | target_tracking | 99.01% | predictive_point | 99.09% | +0.2% | -1%, +1%, -0%, +1% | +0.0% |
| w02-seasonal | scheduled | 99.10% | predictive_point | 99.11% | +0.7% | +1%, +0%, +1%, +1% | +0.1% |
| w03-scheduled-batches | scheduled | 99.23% | predictive_point | 99.26% | -13.5% | -13%, -14%, -14%, -14% | -2.4% |
| w04-random-pulses | target_tracking | 98.96% | predictive_point | 99.04% | -36.5% | -36%, -37%, -37%, -36% | -6.3% |
| w05-step-change | target_tracking | 99.33% | predictive_quantile | 99.05% | -3.0% | -3%, -3%, -3%, -3% | -0.3% |
| w06-clustered-bursts | target_tracking | 99.06% | predictive_quantile | 99.45% | +4.5% | +7%, +5%, +1%, +5% | +1.0% |
| w07-long-sessions | target_tracking | 99.27% | predictive_point | 99.29% | +0.1% | -0%, -0%, -0%, +1% | +0.0% |
| w08-mixed-profiles | target_tracking | 99.05% | predictive_quantile | 99.09% | -0.2% | +0%, +1%, -1%, -1% | -0.0% |
| w09-dwell-shift | scheduled | 99.11% | predictive_quantile | 99.12% | +0.2% | +0%, -0%, +0%, +0% | +0.0% |
| w10-quiet-hours | scheduled | 99.26% | predictive_point | 99.19% | +1.8% | +3%, +1%, +2%, +2% | +0.2% |
| w11-slow-failing-boots | target_tracking | 99.06% | predictive_point | 99.06% | -0.0% | -0%, +0%, -1%, +1% | -0.0% |
| w12-capacity-cap | fixed | 35.72% | predictive_point | 35.72% | -75.0% | -75%, -75%, -75%, -75% | -14.2% |
| w13-telemetry-defects | target_tracking | 99.01% | predictive_point | 99.07% | -0.1% | -0%, +0%, -0%, -0% | -0.0% |
| w14-combined | target_tracking | 99.09% | predictive_quantile | 99.02% | -13.1% | -13%, -13%, -13%, -13% | -2.1% |

## Cost above cold start at exactly 99.0% within 1 s

Interpolated between the settings tried on the tuning seeds. This removes differences in service, but describes the same data that the settings were chosen on.

| Scenario | fixed | reactive | target_tracking | scheduled | predictive_point/seasonal_naive | predictive_point/poisson_linear | predictive_point/tree_poisson | predictive_quantile/seasonal_naive | predictive_quantile/poisson_linear | predictive_quantile/tree_poisson | true_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| w01-stationary | 57.62 | 75.56 | 59.69 | 59.72 | 59.07 | 58.97 | 59.03 | 59.12 | 58.99 | 59.07 | 58.98 |
| w02-seasonal | 77.25 | 78.39 | 57.25 | 56.29 | 56.47 | 57.30 | 56.32 | 57.34 | 57.51 | 57.37 | 56.32 |
| w03-scheduled-batches | 91.93 | 91.04 | 70.57 | 52.75 | 75.62 | 63.59 | 45.36 | 73.42 | 64.39 | 45.43 | 44.73 |
| w04-random-pulses | 273.18 | 114.26 | 97.29 | 615.59 | n/a | 74.91 | 65.81 | n/a | 73.41 | 66.04 | 60.02 |
| w05-step-change | 92.27 | 82.35 | 65.37 | 84.86 | 65.28 | 65.22 | 65.19 | 67.59 | 67.74 | 67.78 | 64.51 |
| w06-clustered-bursts | 234.34 | 186.55 | 132.21 | 301.22 | n/a | 112.73 | 107.21 | n/a | 113.82 | 111.63 | 55.32 |
| w07-long-sessions | 50.83 | 58.63 | 47.45 | 48.29 | 47.26 | 47.30 | 47.16 | 47.29 | 47.34 | 47.13 | 47.32 |
| w08-mixed-profiles | 352.55 | 220.95 | 181.74 | 185.96 | 181.05 | 180.73 | 179.54 | 179.53 | 178.89 | 179.84 | 180.22 |
| w09-dwell-shift | 48.63 | 61.57 | 49.40 | 48.88 | 49.10 | 48.96 | 48.96 | 49.01 | 48.96 | 49.00 | 48.94 |
| w10-quiet-hours | 79.03 | 72.31 | 52.65 | 46.57 | 47.74 | 51.97 | 49.80 | 48.12 | 47.80 | 46.93 | 46.55 |
| w11-slow-failing-boots | 64.81 | 80.34 | 58.72 | 58.33 | 58.57 | 58.44 | 58.39 | 58.82 | 58.72 | 58.81 | 58.33 |
| w12-capacity-cap | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| w13-telemetry-defects | 68.94 | 80.02 | 58.82 | 58.03 | 58.25 | 58.50 | 58.22 | 58.72 | 58.65 | 58.73 | 58.13 |
| w14-combined | 203.99 | 113.53 | 86.63 | 231.88 | n/a | 79.99 | 76.83 | n/a | 81.58 | 78.02 | 52.20 |
