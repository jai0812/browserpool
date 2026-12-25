{{title BrowserPool: technical report}}
{{subtitle Predictive autoscaling for pools of single-use cloud browsers, evaluated in simulation}}
{{byline Jai Sharma, 25 December 2026. For engineers and industry readers.}}

# Summary
**Question.** Does scaling a warm pool on a demand forecast cost less than a well-tuned conventional autoscaler, at the same service level?

**Answer.** Yes, where demand has sharp structure. On a held-out test run once under a plan fixed beforehand, forecasting cut the cost above cold start by 36.6% on random surges, 13.8% on combined effects and 10.1% on scheduled batches. Seven of the other ten feasible scenarios were practically the same. In a later check of other assumptions, savings on batches and combined effects mostly survived, while random surges were less certain.

| Primary scenario | Avoidable cost, as tuned | At equal service | Total cost | Ready within 1 s | 15% goal |
|---|---|---|---|---|---|
| Random surges | -36.6% (-36.8 to -36.5) | -37.9% (-41.4 to -34.4) | -6.3% | 98.54% → 98.59% | Met |
| Combined effects | -13.8% (-14.5 to -13.2) | -10.5% (-11.4 to -9.6) | -2.3% | 99.10% → 98.97% | Missed |
| Scheduled batches | -10.1% (-10.6 to -9.6) | -9.4% (-9.9 to -8.8) | -1.8% | 99.30% → 99.28% | Missed |

Brackets hold 98.3% confidence intervals over ten seeds, so that all three hold together at 95%. Service is shown as conventional → predictive.

> **Scope:** every result is simulated, with invented demand and assumed prices. The project is independent and makes no claim about any provider's systems.

{{contents}}

# The problem
Each session needs its own isolated browser, which is destroyed afterwards. A cold start is assumed to take 2 seconds at the median and 8 seconds at the 95th percentile. The service targets are **99% of requests ready within 1 second** and **99.5% within the 10-second deadline**.

With no warm pool, only 4% to 13% of requests met the 1-second target in the first development comparison. A warm pool is therefore required, and the question is how large to keep it.

A decision made now must cover demand until the next decision has taken effect. That is the lead time: a slow start plus the 15-second control interval.

![The lead time that every policy plans for.](../figures/lead_time.png)

# System design
![Components and the flow of information.](../figures/system.png)

- **Demand generator.** 14 development scenarios and one unseen family. A scenario file and a seed fully determine every request.
- **Event engine.** A purpose-built queue on integer microseconds, with an explicit order for simultaneous events. It models start-up times, failures, host capacity, queues, deadlines, cancellations and outages.
- **Cost ledger.** Exact time in each state, at $0.04 per browser-hour plus $0.001 per launch for a standard browser. These prices are assumptions.
- **Policies.** They see only what an operator could see. All of them share the same launch planner, limits and emergency starts.

![Browser lifecycle. A busy browser never becomes ready again.](../figures/lifecycle.png)

# Policies compared
| Policy | How it sizes the pool |
|---|---|
| Cold start | No spares. The reference point |
| Fixed | A constant number |
| Reactive | Grows under pressure and shrinks after a calm period |
| Target tracking | Decaying average of recent demand over the lead time, plus a reserve that grows with its square root |
| Scheduled | A weekday and weekend timetable learned from past days |
| Predictive point | Same formula as target tracking, with a model's forecast in place of the average |
| Predictive quantile | A high quantile of forecast demand |
| True rate | Same formula, given the hidden true arrival rate. A reference that cannot be deployed |

The point policy differs from target tracking only in its demand estimate, so a difference in cost comes from the forecast.

![One surge handled by target tracking and by the predictive point policy.](../figures/surge.png)

In this example, the moving average keeps the pool large after the surge has ended, while the model's forecast lets it shrink sooner.

# Forecasting
Seven models were compared: a constant, persistence, a seasonal average, a moving average, Poisson regression and two LightGBM variants. They use 31 causal inputs and predict arrivals 15, 30, 60 and 120 seconds ahead at five quantiles.

![Reduction in pinball loss, the error measure for quantile forecasts.](../figures/forecast_gain.png)

- **LightGBM earned its place in 5 of 15 demand series.** A rule fixed before scoring preferred the simplest model within 1% of the best.
- **On smooth demand there is little to learn.** Knowing the true rate would remove less than 2% of the loss in 10 of 15 series. The rest is Poisson noise.
- **Coverage was close to nominal.** For the selected models, the 95% level covered 94% to 95.5% of outcomes.
- **Lasting jumps broke the learned models.** They scored 9% to 20% worse than a moving average there, which is why the controller has a drift guard.

# Failing safely
![Decision path at every control tick.](../figures/fallback.png)

In a stress test with a model that could not follow a jump in demand, the guard raised the share ready within 1 second from 86.4% to 99.6%. An earlier version switched to a more cautious policy and cost 28% more than having no guard, so it was replaced.

# Evaluation method
![Data splits by day.](../figures/splits.png)

- **Paired replays.** Every policy receives identical requests. The run stops if demand differs.
- **Equal tuning effort.** 24 settings for each adjustable policy.
- **A denominator no policy can influence.** Requests count by how long the client was willing to wait. Otherwise a slow policy would look better as its clients gave up.
- **Two comparisons for each claim.** Cost as tuned, and cost interpolated to exactly 99% within 1 second. A saving must hold in both.
- **Seeds are the unit of evidence.** Student's t intervals over whole seeds.
- **One opening.** The code records when held-out data is opened and refuses a different plan afterwards.

![From tuning to a claim.](../figures/method.png)

# Results
## Held-out test
3,885 replays covered 145 demand traces: ten seeds for each known scenario and five for the unseen family, over 11 days each.

![Change in cost above cold start, with confidence intervals.](../figures/final_changes.png)

- **The savings held.** They were close to the validation figures, on seeds and days that nothing had seen.
- **The unseen family was 18.4% cheaper at equal service** (-19.0 to -17.8), using general settings. This is exploratory: the simpler point policy saved under 1% there as tuned.
- **Clustered bursts were mixed:** 4.7% dearer as tuned with better service, and 14.2% cheaper at equal service.
- **Quiet nights were dearer,** by 0.8% as tuned and 2.8% at equal service.
- **The lasting jump is not a reliable saving.** The equal-service difference is about zero, and its sign depends on the interpolation method.
- **Above capacity, no policy met the targets,** so no claim is made.
- **Across the 13 feasible known scenarios,** the average change was -4.8%.

![Validation against the final test.](../figures/held_up.png)

## What it means for the whole bill
Sessions dominate the cost, so a large cut in avoidable cost is a small cut in the total.

![Total cost, split into unavoidable and avoidable parts.](../figures/final_bill.png)

![Avoidable cost of every policy on random surges.](../figures/surge_costs.png)

## Sensitivity to the assumptions
One assumption changed at a time and every policy was retuned with the same 24 settings. This used development data and four seeds from Phase 4, so it shows how results move and is not new proof. By a rule written beforehand, a saving survives if both intervals, as tuned and at equal service, lie below zero.

| Scenario | Survives (of 11 changes) | As tuned, across changes | Exceptions |
|---|---|---|---|
| Combined effects | 10 | -8.0% to -30.2% | A quarter of the traffic |
| Scheduled batches | 9 | 0.0% to -21.7% | 10 s starts, a quarter of the traffic |
| Random surges | 3 | -8.0% to -55.8% | Six inconclusive, two where equal service was not reached |
| Daily cycles | No saving to begin with | -2.6% to +4.7% | Dearer with 3 s and 10 s starts and with four times the traffic |

![Change at equal service, with 95% confidence intervals. "n/a" means equal service was not reached.](../figures/sensitivity.png)

- **Prices barely move the percentages,** although they change the share of the total bill.
- **Random surges are not confirmed here,** even under the usual assumptions: -30.7% at equal service, with an interval from -64.8% to +3.5%. Looking afterwards, one of the four seeds is the cause. Its surges overlap and nearly fill the pool, so both policies need the largest reserve tried. The other three seeds save 37% to 45%.
- **Settings do not transfer.** With settings frozen in Phase 4 and a quarter of the traffic, the predictive policies served only 95.8% to 97.8% within 1 second. Retune when traffic or start-up times change.

## Real browser starts
Measured on one laptop (Apple M5, Chrome 159, headless), with 40 sessions of each kind in random order. Every session had its own process and empty profile, and loaded a small local page.

| Start | Median wait | 5th to 95th percentile | Ready within 1 s |
|---|---|---|---|
| Cold | 0.311 s | 0.252 to 0.441 s | 40 of 40 |
| Prewarmed | 0.041 s | 0.038 to 0.044 s | 40 of 40 |

The simulator assumes a 2 s median, which allows for a cloud service that also starts a machine or container. At laptop speeds, cold starts would already meet the 1-second target for this page. Measure real start-up times before paying for a warm pool. This is not a measurement of any provider.

# When to use forecasting
| Situation | Suggestion from these results |
|---|---|
| Smooth or strongly regular demand | Use target tracking or a timetable. Forecasting adds complexity for little gain |
| Traffic or start-up times that change | Tune the policy again. Old settings can miss the target |
| Surges with a typical length | Forecasting is worth testing. In the example above, the gain came from releasing spares sooner |
| Scheduled jobs | Modest gain over a timetable |
| Demand that can change for good | Use a drift guard and a conventional fallback |
| Demand near capacity | Add capacity first. No policy can fix it |

# Verification
- **Tests:** 341 passed, none failed or skipped. Coverage is 94% overall and 97% for the simulator, policies, forecasting and evaluation.
- **Random search:** 48,000 random workloads, with every rule checked after every event.
- **Outside answers:** with a fixed start-up time, ready times match a textbook recursion to the microsecond. Waiting times agree with the Erlang C formula within sampling error.
- **Planted bugs:** faults such as reusing a browser were added on purpose, and the checks caught them.
- **Speed:** about 150,000 to 190,000 requests per second on one core of an Apple M5.

![Tests at the end of each step.](../figures/tests.png)

# Limitations
- **External validity.** Demand, prices and start-up times are synthetic. Nothing here shows that the savings hold on real traffic.
- **Service on random surges.** Neither policy reached 99% within 1 second. On some seeds, overlapping surges exceeded the 300-browser limit. Three of ten seeds were compared at the conventional policy's own service level.
- **Service on combined effects.** The predictive policy ended just below the target, at 98.97%. The plan allowed a drop of up to 0.5 points.
- **Interval meaning.** Intervals cover differences between seeds, not errors in the assumptions.
- **Client behaviour.** Clients never retry, and session length does not depend on the customer.

# Reproducing the results
The project needs `uv`, Make and, on a Mac, `libomp`. After setup it runs offline.

```bash
make setup
make check
uv run browserpool compare --config configs/experiments/predictive-validation.yaml --workers 8
uv run browserpool sensitivity --workers 7
```

The complete report contains the experiment records, decisions and full result tables.
