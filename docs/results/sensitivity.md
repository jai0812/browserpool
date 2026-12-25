# Sensitivity to prices, start-up times, sessions and traffic

Simulated development data and assumed prices. Tuned separately for each condition on seeds [11, 17, 23], evaluated on seeds [31, 37, 41, 43], days 28 to 35.

Changes compare the predictive with the conventional policy in cost above cold start; negative means cheaper. Brackets hold 95% confidence intervals.

† Cold start served under 95% by the deadline, so it avoids session costs that both policies pay. Percentages are then understated; compare total cost.
‡ A compared policy was tuned to the smallest or largest reserve tried.

## w02-seasonal

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| usual | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.9% to +0.5%) | +0.2% (-0.1% to +0.5%) | -0.0% | practically the same |
| boot-1s | target_tracking | 99.15% | predictive_point | 99.11% | -1.1% (-1.5% to -0.6%) | -0.0% (-0.4% to +0.4%) | -0.1% | practically the same |
| boot-3s | scheduled | 99.05% | predictive_point | 99.15% | +2.9% (+1.8% to +4.0%) | +1.2% (+0.8% to +1.6%) | +0.4% | dearer |
| boot-10s†‡ | scheduled | 99.47% | predictive_quantile | 99.33% | +4.7% (+4.4% to +5.1%) | +6.1% (+5.4% to +6.8%); 4 seeds at own level | +2.1% | dearer |
| sessions-half | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.9% to +0.5%) | +0.2% (-0.1% to +0.5%) | -0.0% | practically the same |
| sessions-double | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.8% to +0.5%) | +0.2% (-0.1% to +0.4%) | -0.0% | practically the same |
| traffic-quarter | target_tracking | 99.02% | predictive_point | 99.00% | -2.6% (-3.1% to -2.2%) | -2.1% (-3.5% to -0.7%) | -0.6% | cheaper |
| traffic-4x‡ | scheduled | 99.74% | predictive_quantile | 99.60% | +3.3% (+1.0% to +5.7%) | +9.8% (+9.0% to +10.7%); 4 seeds at own level | +0.2% | dearer |
| free-launches | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.9% to +0.5%) | +0.2% (-0.1% to +0.5%) | -0.0% | practically the same |
| launches-5x | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.8% to +0.4%) | +0.2% (-0.1% to +0.4%) | -0.0% | practically the same |
| idle-half | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.8% to +0.5%) | +0.2% (-0.1% to +0.4%) | -0.0% | practically the same |
| idle-double | target_tracking | 99.31% | predictive_point | 99.30% | -0.2% (-0.9% to +0.5%) | +0.2% (-0.1% to +0.5%) | -0.0% | practically the same |

Without retuning (settings frozen in Phase 4):

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change | Change in total cost |
|---|---|---|---|---|---|---|
| usual | scheduled | 99.00% | predictive_point | 98.92% | -1.0% (-2.0% to -0.1%) | -0.1% |
| boot-1s | scheduled | 99.47% | predictive_point | 98.65% | -18.5% (-19.3% to -17.8%) | -2.0% |
| boot-3s | scheduled | 98.47% | predictive_point | 99.20% | +12.5% (+11.8% to +13.2%) | +1.7% |
| boot-10s | scheduled | 99.47% | predictive_point | 99.84% | +11.3% (+11.0% to +11.7%) | +5.1% |
| sessions-half | scheduled | 99.00% | predictive_point | 98.92% | -1.0% (-2.0% to -0.0%) | -0.2% |
| sessions-double | scheduled | 99.00% | predictive_point | 98.92% | -1.0% (-1.9% to -0.1%) | -0.1% |
| traffic-quarter | scheduled | 97.27% | predictive_point | 95.76% | -13.4% (-15.1% to -11.8%) | -2.7% |
| traffic-4x | scheduled | 99.80% | predictive_point | 99.88% | +15.7% (+15.2% to +16.3%) | +1.1% |
| free-launches | scheduled | 99.00% | predictive_point | 98.92% | -1.1% (-2.0% to -0.1%) | -0.2% |
| launches-5x | scheduled | 99.00% | predictive_point | 98.92% | -0.9% (-1.7% to -0.0%) | -0.0% |
| idle-half | scheduled | 99.00% | predictive_point | 98.92% | -0.9% (-1.8% to -0.1%) | -0.1% |
| idle-double | scheduled | 99.00% | predictive_point | 98.92% | -1.1% (-2.1% to -0.1%) | -0.2% |

## w03-scheduled-batches

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| usual | scheduled | 99.32% | predictive_point | 99.29% | -11.2% (-11.8% to -10.6%) | -10.2% (-11.4% to -8.9%) | -2.0% | cheaper |
| boot-1s | scheduled | 99.35% | predictive_point | 99.11% | -20.4% (-20.9% to -20.0%) | -14.1% (-15.6% to -12.7%) | -3.3% | cheaper |
| boot-3s† | scheduled | 99.55% | predictive_point | 99.08% | -17.3% (-18.1% to -16.4%) | -8.8% (-9.7% to -7.8%) | -3.8% | cheaper |
| boot-10s†‡ | scheduled | 99.01% | predictive_point | 99.25% | -1.9% (-2.7% to -1.2%) | n/a; 4 seeds at own level | -0.9% | not settled: equal service not reached |
| sessions-half | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-12.1% to -10.9%) | -10.4% (-11.7% to -9.2%) | -2.6% | cheaper |
| sessions-double | scheduled | 99.32% | predictive_point | 99.29% | -10.7% (-11.2% to -10.1%) | -9.6% (-10.9% to -8.4%) | -1.3% | cheaper |
| traffic-quarter | scheduled | 99.02% | predictive_point | 99.37% | -0.0% (-1.9% to +1.8%) | -6.0% (-7.3% to -4.8%) | -0.0% | cheaper only at equal service |
| traffic-4x‡ | scheduled | 99.34% | predictive_quantile | 99.13% | -21.7% (-22.0% to -21.4%) | -17.9% (-18.5% to -17.2%); 4 seeds at own level | -2.0% | cheaper, goal met |
| free-launches | scheduled | 99.32% | predictive_point | 99.29% | -11.1% (-11.7% to -10.5%) | -10.1% (-11.4% to -8.8%) | -2.9% | cheaper |
| launches-5x | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-11.9% to -11.1%) | -10.4% (-11.6% to -9.2%) | -1.0% | cheaper |
| idle-half | scheduled | 99.32% | predictive_point | 99.29% | -10.8% (-11.3% to -10.3%) | -9.7% (-10.9% to -8.5%) | -1.1% | cheaper |
| idle-double | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-12.1% to -10.8%) | -10.4% (-11.7% to -9.2%) | -3.3% | cheaper |

Without retuning (settings frozen in Phase 4):

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change | Change in total cost |
|---|---|---|---|---|---|---|
| usual | scheduled | 99.32% | predictive_point | 99.29% | -11.2% (-11.8% to -10.6%) | -2.0% |
| boot-1s | scheduled | 99.61% | predictive_point | 99.11% | -25.7% (-26.4% to -25.0%) | -4.3% |
| boot-3s | scheduled | 98.98% | predictive_point | 99.50% | +0.4% (-0.3% to +1.1%) | +0.1% |
| boot-10s | scheduled | 99.46% | predictive_point | 99.91% | +7.0% (+6.2% to +7.7%) | +3.4% |
| sessions-half | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-12.1% to -10.9%) | -2.6% |
| sessions-double | scheduled | 99.32% | predictive_point | 99.29% | -10.7% (-11.2% to -10.1%) | -1.3% |
| traffic-quarter | scheduled | 99.02% | predictive_point | 97.44% | -22.3% (-23.4% to -21.2%) | -7.0% |
| traffic-4x | scheduled | 99.83% | predictive_point | 99.91% | -12.2% (-12.5% to -11.9%) | -1.4% |
| free-launches | scheduled | 99.32% | predictive_point | 99.29% | -11.1% (-11.7% to -10.5%) | -2.9% |
| launches-5x | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-11.9% to -11.1%) | -1.0% |
| idle-half | scheduled | 99.32% | predictive_point | 99.29% | -10.8% (-11.3% to -10.3%) | -1.1% |
| idle-double | scheduled | 99.32% | predictive_point | 99.29% | -11.5% (-12.1% to -10.8%) | -3.3% |

## w04-random-pulses

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| usual | target_tracking | 98.63% | predictive_point | 98.70% | -36.5% (-36.9% to -36.2%) | -30.7% (-64.8% to +3.5%) | -6.3% | cheaper only as tuned |
| boot-1s | target_tracking | 98.75% | predictive_point | 98.97% | -31.0% (-31.2% to -30.8%) | -28.3% (-59.6% to +3.1%) | -4.5% | cheaper only as tuned |
| boot-3s | reactive | 98.92% | predictive_point | 98.88% | -44.7% (-45.1% to -44.2%) | -43.3% (-46.5% to -40.1%); 4 seeds at own level | -11.0% | cheaper, goal met |
| boot-10s†‡ | reactive | 98.64% | predictive_quantile | 98.81% | -32.0% (-33.9% to -30.2%) | n/a; 4 seeds at own level | -17.8% | not settled: equal service not reached |
| sessions-half | target_tracking | 98.62% | predictive_point | 98.69% | -37.1% (-37.5% to -36.8%) | -40.3% (-48.0% to -32.6%); 1 seeds at own level | -8.2% | cheaper, goal met |
| sessions-double | target_tracking | 98.63% | predictive_point | 98.70% | -35.5% (-35.8% to -35.1%) | -27.4% (-67.8% to +12.9%) | -4.3% | cheaper only as tuned |
| traffic-quarter | target_tracking | 98.55% | predictive_quantile | 98.87% | -8.0% (-9.3% to -6.7%) | -16.3% (-20.3% to -12.3%); 1 seeds at own level | -2.1% | cheaper |
| traffic-4x‡ | reactive | 98.67% | predictive_quantile | 98.69% | -55.8% (-57.0% to -54.7%) | n/a; 4 seeds at own level | -7.8% | not settled: equal service not reached |
| free-launches | target_tracking | 98.63% | predictive_point | 98.70% | -37.4% (-37.7% to -37.0%) | -31.3% (-66.1% to +3.5%) | -9.6% | cheaper only as tuned |
| launches-5x | target_tracking | 98.63% | predictive_point | 98.70% | -33.7% (-34.1% to -33.4%) | -28.5% (-60.3% to +3.4%) | -2.7% | cheaper only as tuned |
| idle-half | target_tracking | 98.63% | predictive_point | 98.70% | -34.6% (-35.1% to -34.2%) | -29.2% (-61.8% to +3.4%) | -3.4% | cheaper only as tuned |
| idle-double | target_tracking | 98.63% | predictive_point | 98.70% | -37.6% (-37.9% to -37.3%) | -31.5% (-66.5% to +3.6%) | -10.8% | cheaper only as tuned |

Without retuning (settings frozen in Phase 4):

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change | Change in total cost |
|---|---|---|---|---|---|---|
| usual | target_tracking | 98.63% | predictive_point | 98.70% | -36.5% (-36.9% to -36.2%) | -6.3% |
| boot-1s | target_tracking | 98.75% | predictive_point | 98.49% | -40.9% (-41.2% to -40.6%) | -6.0% |
| boot-3s | target_tracking | 98.61% | predictive_point | 98.88% | -31.4% (-31.8% to -31.1%) | -6.6% |
| boot-10s | target_tracking | 98.15% | predictive_point | 99.07% | -16.6% (-16.9% to -16.3%) | -8.7% |
| sessions-half | target_tracking | 98.62% | predictive_point | 98.69% | -37.1% (-37.5% to -36.8%) | -8.2% |
| sessions-double | target_tracking | 98.63% | predictive_point | 98.70% | -35.5% (-35.8% to -35.1%) | -4.3% |
| traffic-quarter | target_tracking | 98.96% | predictive_point | 97.81% | -38.6% (-39.2% to -38.1%) | -11.1% |
| traffic-4x | target_tracking | 98.11% | predictive_point | 99.16% | -29.8% (-30.3% to -29.2%) | -3.3% |
| free-launches | target_tracking | 98.63% | predictive_point | 98.70% | -37.4% (-37.7% to -37.0%) | -9.6% |
| launches-5x | target_tracking | 98.63% | predictive_point | 98.70% | -33.7% (-34.1% to -33.4%) | -2.7% |
| idle-half | target_tracking | 98.63% | predictive_point | 98.70% | -34.6% (-35.1% to -34.2%) | -3.4% |
| idle-double | target_tracking | 98.63% | predictive_point | 98.70% | -37.6% (-37.9% to -37.3%) | -10.8% |

## w14-combined

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change as tuned | Change at equal service | Change in total cost | Finding |
|---|---|---|---|---|---|---|---|---|
| usual | target_tracking | 99.15% | predictive_point | 99.19% | -10.3% (-10.7% to -9.9%) | -11.3% (-15.3% to -7.4%) | -1.7% | cheaper |
| boot-1s | target_tracking | 99.15% | predictive_point | 99.16% | -11.6% (-11.8% to -11.4%) | -11.4% (-16.1% to -6.7%) | -1.6% | cheaper |
| boot-3s | target_tracking | 99.24% | predictive_quantile | 99.23% | -10.3% (-10.5% to -10.1%) | -9.7% (-13.7% to -5.8%) | -2.1% | cheaper |
| boot-10s† | target_tracking | 99.17% | predictive_point | 99.19% | -8.0% (-8.2% to -7.7%) | -8.4% (-11.9% to -4.9%) | -4.0% | cheaper |
| sessions-half | target_tracking | 99.14% | predictive_point | 99.17% | -10.5% (-10.9% to -10.1%) | -11.6% (-15.8% to -7.4%) | -2.3% | cheaper |
| sessions-double | target_tracking | 99.15% | predictive_point | 99.19% | -9.9% (-10.3% to -9.4%) | -10.8% (-14.6% to -7.1%) | -1.1% | cheaper |
| traffic-quarter | target_tracking | 99.33% | predictive_quantile | 99.08% | -11.1% (-12.0% to -10.2%) | -4.3% (-9.4% to +0.8%) | -3.2% | cheaper only as tuned |
| traffic-4x‡ | target_tracking | 99.23% | predictive_quantile | 99.11% | -30.2% (-31.2% to -29.2%) | -25.8% (-29.6% to -21.9%) | -3.9% | cheaper, goal met |
| free-launches | target_tracking | 99.15% | predictive_point | 99.19% | -10.7% (-11.1% to -10.3%) | -11.7% (-15.7% to -7.8%) | -2.4% | cheaper |
| launches-5x | target_tracking | 99.15% | predictive_point | 99.19% | -9.0% (-9.6% to -8.4%) | -9.9% (-13.9% to -6.0%) | -0.8% | cheaper |
| idle-half | target_tracking | 99.15% | predictive_point | 99.19% | -9.5% (-10.0% to -9.0%) | -10.5% (-14.3% to -6.7%) | -0.9% | cheaper |
| idle-double | target_tracking | 99.15% | predictive_point | 99.19% | -10.7% (-11.1% to -10.3%) | -11.8% (-15.8% to -7.8%) | -3.0% | cheaper |

Without retuning (settings frozen in Phase 4):

| Condition | Conventional | Within 1 s | Predictive | Within 1 s | Change | Change in total cost |
|---|---|---|---|---|---|---|
| usual | target_tracking | 99.15% | predictive_quantile | 98.98% | -14.4% (-14.7% to -14.1%) | -2.4% |
| boot-1s | target_tracking | 99.15% | predictive_quantile | 98.88% | -18.8% (-19.4% to -18.3%) | -2.6% |
| boot-3s | target_tracking | 99.24% | predictive_quantile | 99.23% | -10.3% (-10.5% to -10.1%) | -2.1% |
| boot-10s | target_tracking | 99.39% | predictive_quantile | 99.71% | +0.7% (+0.3% to +1.0%) | +0.3% |
| sessions-half | target_tracking | 99.14% | predictive_quantile | 98.97% | -14.7% (-15.0% to -14.4%) | -3.3% |
| sessions-double | target_tracking | 99.15% | predictive_quantile | 98.98% | -13.8% (-14.2% to -13.4%) | -1.5% |
| traffic-quarter | target_tracking | 99.33% | predictive_quantile | 97.45% | -32.1% (-32.7% to -31.5%) | -9.4% |
| traffic-4x | target_tracking | 98.51% | predictive_quantile | 99.36% | +3.9% (+2.5% to +5.3%) | +0.4% |
| free-launches | target_tracking | 99.15% | predictive_quantile | 98.98% | -15.1% (-15.5% to -14.7%) | -3.4% |
| launches-5x | target_tracking | 99.15% | predictive_quantile | 98.98% | -12.0% (-12.4% to -11.6%) | -1.0% |
| idle-half | target_tracking | 99.15% | predictive_quantile | 98.98% | -13.2% (-13.5% to -12.8%) | -1.3% |
| idle-double | target_tracking | 99.15% | predictive_quantile | 98.98% | -15.1% (-15.4% to -14.8%) | -4.2% |
