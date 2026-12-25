# predictive-stress

Simulated demand and assumed prices. Tuned on seeds [11], evaluated on seeds [17, 23], days 28 to 32.
Targets: 99.0% ready within 1 s and 99.5% by the deadline.

| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start | Idle hours | Launches | Met targets in tuning | Met targets here |
|---|---|---|---|---|---|---|---|---|---|
| x01-incidents | cold | 10.50% | 97.86% | 325.32 | 0.00 | 1.6 | 137176 | no | no |
| x01-incidents | target_tracking | 99.49% | 100.00% | 373.03 | 47.71 | 998.1 | 140646 | yes | yes |
| x01-incidents | scheduled | 99.17% | 99.97% | 373.01 | 47.69 | 1000.5 | 140596 | yes | yes |
| x01-incidents | predictive_point | 99.52% | 100.00% | 372.96 | 47.64 | 996.1 | 140645 | yes | yes |
| x02-lost-metrics | cold | 9.71% | 98.94% | 328.08 | 0.00 | 1.8 | 137723 | no | no |
| x02-lost-metrics | target_tracking | 99.20% | 100.00% | 369.82 | 41.73 | 953.8 | 139217 | yes | yes |
| x02-lost-metrics | scheduled | 99.15% | 100.00% | 366.94 | 38.86 | 882.2 | 139212 | yes | yes |
| x02-lost-metrics | predictive_point | 99.45% | 100.00% | 371.63 | 43.54 | 999.1 | 139216 | yes | yes |
| x03-falling-demand | cold | 8.50% | 99.19% | 457.97 | 0.00 | 1.0 | 192634 | no | no |
| x03-falling-demand | target_tracking | 99.65% | 100.00% | 511.93 | 53.96 | 1255.1 | 194248 | yes | yes |
| x03-falling-demand | scheduled | 99.66% | 100.00% | 527.19 | 69.22 | 1636.4 | 194259 | yes | yes |
| x03-falling-demand | predictive_point | 99.67% | 100.00% | 511.99 | 54.02 | 1256.6 | 194248 | yes | yes |
| w05-step-change | cold | 8.75% | 99.14% | 428.64 | 0.00 | 1.1 | 180497 | no | no |
| w05-step-change | target_tracking | 99.60% | 100.00% | 480.08 | 51.44 | 1190.3 | 182147 | yes | yes |
| w05-step-change | scheduled | 99.46% | 100.00% | 492.50 | 63.86 | 1500.9 | 182144 | yes | yes |
| w05-step-change | predictive_point | 99.63% | 100.00% | 480.44 | 51.80 | 1199.3 | 182146 | yes | yes |

## Best conventional against best predictive policy

Each is the cheapest that met the targets on the tuning seeds. The change is in cost above cold start; negative means that the predictive policy was cheaper.

| Scenario | Conventional | Within 1 s | Predictive | Within 1 s | Change above cold start | Change by seed | Change in total cost |
|---|---|---|---|---|---|---|---|
| x01-incidents | scheduled | 99.17% | predictive_point | 99.52% | -0.1% | +0%, -0% | -0.0% |
| x02-lost-metrics | scheduled | 99.15% | predictive_point | 99.45% | +12.0% | +11%, +13% | +1.3% |
| x03-falling-demand | target_tracking | 99.65% | predictive_point | 99.67% | +0.1% | -0%, +1% | +0.0% |
| w05-step-change | target_tracking | 99.60% | predictive_point | 99.63% | +0.7% | +0%, +1% | +0.1% |

## Cost above cold start at exactly 99.0% within 1 s

Interpolated between the settings tried on the tuning seeds. This removes differences in service, but describes the same data that the settings were chosen on.

| Scenario | target_tracking | scheduled | predictive_point/seasonal_naive | predictive_point/poisson_linear | predictive_point/tree_poisson |
|---|---|---|---|---|---|
| x01-incidents | 21.64 | 23.13 | 21.49 | 21.49 | 21.45 |
| x02-lost-metrics | 19.72 | 18.77 | 19.27 | 19.37 | 19.21 |
| x03-falling-demand | 22.82 | 29.76 | 22.83 | 22.78 | 22.78 |
| w05-step-change | 21.56 | 28.54 | 21.60 | 21.61 | 21.59 |
