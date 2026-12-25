# baselines-development

Simulated demand and assumed prices. Tuned on seeds [11], evaluated on seeds [17, 23], days 28 to 32.
Targets: 99.0% ready within 1 s and 99.5% by the deadline.

| Scenario | Policy | Within 1 s | By deadline | Cost (USD) | Cost above cold start | Idle hours | Launches | Met targets in tuning | Met targets here |
|---|---|---|---|---|---|---|---|---|---|
| w01-stationary | cold | 10.77% | 98.77% | 327.29 | 0.00 | 1.2 | 137382 | no | no |
| w01-stationary | fixed | 99.40% | 100.00% | 369.13 | 41.84 | 944.2 | 139109 | yes | yes |
| w01-stationary | reactive | 99.45% | 100.00% | 380.92 | 53.63 | 1238.9 | 139109 | yes | yes |
| w01-stationary | target_tracking | 99.48% | 100.00% | 371.07 | 43.78 | 992.6 | 139111 | yes | yes |
| w01-stationary | scheduled | 99.49% | 100.00% | 372.06 | 44.77 | 1017.4 | 139110 | yes | yes |
| w02-seasonal | cold | 10.02% | 98.87% | 319.17 | 0.00 | 1.9 | 134432 | no | no |
| w02-seasonal | fixed | 99.47% | 100.00% | 376.36 | 57.19 | 1337.1 | 136010 | yes | yes |
| w02-seasonal | reactive | 99.53% | 100.00% | 372.59 | 53.42 | 1242.9 | 136010 | yes | yes |
| w02-seasonal | target_tracking | 99.42% | 100.00% | 361.22 | 42.05 | 958.6 | 136008 | yes | yes |
| w02-seasonal | scheduled | 99.06% | 100.00% | 357.37 | 38.20 | 862.4 | 136009 | yes | yes |
| w03-scheduled-batches | cold | 13.11% | 97.98% | 164.59 | 0.00 | 2.7 | 68873 | no | no |
| w03-scheduled-batches | fixed | 99.01% | 100.00% | 229.02 | 64.43 | 1527.0 | 70287 | yes | yes |
| w03-scheduled-batches | reactive | 99.09% | 100.00% | 232.14 | 67.55 | 1604.8 | 70293 | yes | yes |
| w03-scheduled-batches | target_tracking | 99.07% | 100.00% | 212.34 | 47.75 | 1109.5 | 70306 | yes | yes |
| w03-scheduled-batches | scheduled | 99.22% | 100.00% | 200.82 | 36.22 | 815.0 | 70552 | yes | yes |
| w04-random-pulses | cold | 10.25% | 98.75% | 345.08 | 0.00 | 1.3 | 145118 | no | no |
| w04-random-pulses | fixed | 99.34% | 100.00% | 547.57 | 202.49 | 4953.7 | 147022 | yes | yes |
| w04-random-pulses | reactive | 99.16% | 100.00% | 423.38 | 78.30 | 1845.2 | 147165 | yes | yes |
| w04-random-pulses | target_tracking | 98.92% | 100.00% | 408.28 | 63.20 | 1470.7 | 147049 | yes | no |
| w04-random-pulses | scheduled | 99.50% | 100.00% | 871.64 | 526.56 | 12326.5 | 175092 | yes | yes |
| w05-step-change | cold | 8.75% | 99.14% | 428.64 | 0.00 | 1.1 | 180497 | no | no |
| w05-step-change | fixed | 99.73% | 100.00% | 503.69 | 75.06 | 1780.8 | 182144 | yes | yes |
| w05-step-change | reactive | 99.64% | 100.00% | 492.06 | 63.42 | 1489.7 | 182151 | yes | yes |
| w05-step-change | target_tracking | 99.60% | 100.00% | 480.08 | 51.44 | 1190.3 | 182147 | yes | yes |
| w05-step-change | scheduled | 99.46% | 100.00% | 492.50 | 63.86 | 1500.9 | 182144 | yes | yes |
| w06-clustered-bursts | cold | 8.40% | 99.02% | 317.20 | 0.00 | 2.4 | 133230 | no | no |
| w06-clustered-bursts | fixed | 98.57% | 100.00% | 466.21 | 149.01 | 3646.8 | 134628 | yes | no |
| w06-clustered-bursts | reactive | 99.13% | 100.00% | 452.83 | 135.64 | 3307.6 | 134810 | yes | yes |
| w06-clustered-bursts | target_tracking | 99.02% | 100.00% | 409.12 | 91.92 | 2199.2 | 135410 | yes | yes |
| w06-clustered-bursts | scheduled | 99.02% | 100.00% | 522.66 | 205.47 | 5030.3 | 135698 | yes | yes |
| w07-long-sessions | cold | 13.22% | 98.04% | 245.97 | 0.00 | 2.6 | 68116 | no | no |
| w07-long-sessions | fixed | 99.28% | 100.00% | 281.43 | 35.46 | 760.5 | 69477 | yes | yes |
| w07-long-sessions | reactive | 99.29% | 100.00% | 285.61 | 39.65 | 865.1 | 69477 | yes | yes |
| w07-long-sessions | target_tracking | 99.61% | 100.00% | 282.14 | 36.17 | 778.2 | 69478 | yes | yes |
| w07-long-sessions | scheduled | 99.20% | 100.00% | 279.48 | 33.51 | 711.7 | 69476 | yes | yes |
| w08-mixed-profiles | cold | 11.30% | 97.47% | 433.30 | 0.00 | 12.6 | 135691 | no | no |
| w08-mixed-profiles | fixed | 99.24% | 99.95% | 678.70 | 245.39 | 2214.2 | 139170 | yes | yes |
| w08-mixed-profiles | reactive | 99.30% | 99.91% | 600.19 | 166.89 | 1948.5 | 139075 | yes | yes |
| w08-mixed-profiles | target_tracking | 99.36% | 99.93% | 567.08 | 133.77 | 1526.2 | 139101 | yes | yes |
| w08-mixed-profiles | scheduled | 99.48% | 99.91% | 580.46 | 147.16 | 1767.2 | 139068 | yes | yes |
| w09-dwell-shift | cold | 12.78% | 98.14% | 235.30 | 0.00 | 2.3 | 81363 | no | no |
| w09-dwell-shift | fixed | 99.10% | 100.00% | 268.58 | 33.28 | 721.8 | 82890 | yes | yes |
| w09-dwell-shift | reactive | 99.21% | 100.00% | 277.24 | 41.94 | 938.3 | 82890 | yes | yes |
| w09-dwell-shift | target_tracking | 98.98% | 100.00% | 268.38 | 33.08 | 716.7 | 82890 | yes | no |
| w09-dwell-shift | scheduled | 99.05% | 100.00% | 268.42 | 33.12 | 717.7 | 82890 | yes | yes |
| w10-quiet-hours | cold | 9.85% | 98.97% | 286.52 | 0.00 | 0.8 | 120640 | no | no |
| w10-quiet-hours | fixed | 99.62% | 100.00% | 346.79 | 60.27 | 1366.6 | 124478 | yes | yes |
| w10-quiet-hours | reactive | 99.58% | 100.00% | 335.15 | 48.62 | 1125.7 | 122546 | yes | yes |
| w10-quiet-hours | target_tracking | 99.50% | 100.00% | 324.98 | 38.46 | 879.2 | 122255 | yes | yes |
| w10-quiet-hours | scheduled | 99.26% | 100.00% | 319.03 | 32.51 | 737.9 | 121967 | yes | yes |
| w11-slow-failing-boots | cold | 10.60% | 98.76% | 327.09 | 0.00 | 1.3 | 137295 | no | no |
| w11-slow-failing-boots | fixed | 99.59% | 100.00% | 376.64 | 49.55 | 1136.0 | 139033 | yes | yes |
| w11-slow-failing-boots | reactive | 99.48% | 100.00% | 381.45 | 54.36 | 1256.2 | 139035 | yes | yes |
| w11-slow-failing-boots | target_tracking | 99.49% | 100.00% | 370.91 | 43.82 | 992.7 | 139033 | yes | yes |
| w11-slow-failing-boots | scheduled | 99.16% | 100.00% | 367.24 | 40.15 | 901.1 | 139030 | yes | yes |
| w12-capacity-cap | cold | 4.03% | 82.43% | 549.34 | 0.00 | 0.9 | 233041 | no | no |
| w12-capacity-cap | fixed | 36.07% | 82.83% | 614.48 | 65.14 | 1556.9 | 234168 | no | no |
| w12-capacity-cap | reactive | 34.84% | 82.78% | 607.11 | 57.77 | 1380.2 | 234002 | no | no |
| w12-capacity-cap | target_tracking | 36.12% | 82.96% | 585.69 | 36.35 | 829.6 | 234524 | no | no |
| w12-capacity-cap | scheduled | 36.03% | 82.91% | 580.20 | 30.86 | 695.2 | 234354 | no | no |
| w13-telemetry-defects | cold | 10.41% | 98.78% | 327.53 | 0.00 | 1.3 | 137481 | no | no |
| w13-telemetry-defects | fixed | 99.35% | 100.00% | 377.00 | 49.47 | 1137.2 | 139178 | yes | yes |
| w13-telemetry-defects | reactive | 99.45% | 100.00% | 381.40 | 53.87 | 1246.9 | 139184 | yes | yes |
| w13-telemetry-defects | target_tracking | 99.41% | 100.00% | 371.04 | 43.51 | 988.1 | 139178 | yes | yes |
| w13-telemetry-defects | scheduled | 99.16% | 100.00% | 367.40 | 39.88 | 897.4 | 139175 | yes | yes |
| w14-combined | cold | 9.90% | 98.80% | 315.71 | 0.00 | 2.3 | 106007 | no | no |
| w14-combined | fixed | 99.49% | 100.00% | 468.46 | 152.74 | 3723.8 | 107384 | yes | yes |
| w14-combined | reactive | 99.06% | 100.00% | 393.12 | 77.41 | 1841.7 | 107333 | yes | yes |
| w14-combined | target_tracking | 99.07% | 100.00% | 374.95 | 59.24 | 1383.8 | 107478 | yes | yes |
| w14-combined | scheduled | 99.65% | 100.00% | 525.43 | 209.72 | 5117.8 | 108548 | yes | yes |
