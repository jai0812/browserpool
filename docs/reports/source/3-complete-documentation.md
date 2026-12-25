{{title BrowserPool: complete documentation}}
{{subtitle What was built, how and why, what was found, and the full project record}}
{{byline Jai Sharma, 25 December 2026.}}

> **In one paragraph:** BrowserPool tests whether demand forecasts can keep enough cloud browsers ready while wasting less money than ordinary autoscaling. In simulation, forecasting cut the avoidable cost by 37% on random surges, 14% on combined effects and 10% on scheduled batches, and made little or no difference on most other demand. When the assumptions were changed, the savings on scheduled batches and combined effects mostly survived, while those on random surges were less certain.

**How to read this document.** Part 1 tells the story. Part 2 describes the system. Part 3 gives the results. Part 4 is the project record: the daily log, every experiment, every design decision and the full result tables.

{{contents}}

{{pagebreak}}

# Part 1: The story
## The problem it solves
Automated tools often need a real web browser running in the cloud. Each session gets its own fresh browser, which is destroyed afterwards so that no data passes between customers.

A start usually takes 2 seconds in this project's assumptions, and one in twenty takes 8 seconds or more. Keeping browsers warm removes the wait but costs money while they sit idle.

![The balancing act behind every warm pool.](../figures/problem.png)

An autoscaler chooses the size of the pool. Conventional ones react to recent demand. A predictive one tries to prepare before demand arrives. This project measures when that is worth it.

## What it is useful for
- **Teams running warm pools** can see which demand patterns justify forecasting.
- **Engineers** can test a scaling policy against strong baselines on identical demand.
- **Students and reviewers** can follow a full machine learning evaluation, from leakage tests to a locked final test.

It is a research project, not a product. Real browsers were started only to measure how long that takes.

## What was done each day
![Work by day.](../figures/timeline.png)

| Day | Work | Main finding |
|---|---|---|
| 21 December | Phases 0 to 3: rules and environment, simulator, conventional policies, forecasting. First upload to GitHub | Conventional policies are hard to beat. Machine learning forecasts better only where demand has sharp structure |
| 23 December | Phase 4: policies that act on forecasts, a safe fallback, validation and stress tests | Better forecasts save money on surges, batches and combined effects |
| 24 December | Phase 5: written plan, rehearsal, final test, sensitivity check, reports | The savings held on data nothing had seen |
| 25 December | Phases 6 and 7: real browser starts, local API, live dashboard, website | Real browsers on a laptop start much faster than the simulation assumes |

The full daily log is in Part 4.

## How the work was organised
Each phase ended at a gate: all tests, a deep random search and a small end-to-end run had to pass before the next one began.

![Tests passed at the end of each step.](../figures/tests.png)

## Mistakes found and fixed
Corrections are part of the evidence, so they are kept.

| Problem | How it was found | What changed |
|---|---|---|
| An interrupted request waited while a browser sat idle on another host | Deep random search. The usual 400 cases missed it | Fixed, and the deep search became a required gate |
| Conventional policies looked too expensive | Every setting tried already met the target | Wider ranges, which changed the cheapest policy in 8 of 13 scenarios |
| The first drift guard cost more than having none | Comparison at equal service | It now keeps the same safety reserve |
| The timetable would have used old data in the final test | Review of the plan | It now learns from the 28 days just before the test |
| Differences of about 1% were being called wins | Rehearsal | Anything within 2% is now "practically the same" |
| The separate check disagreed on one row | Recalculation of the final test | The check was wrong, not the report. It was corrected and then agreed |

# Part 2: The system
## Architecture
{{include docs/ARCHITECTURE.md shift=2 skip_title=1 figures=system,lifecycle,fallback}}

## Why the pool must look ahead
![The lead time.](../figures/lead_time.png)

## Demand
![Six of the 14 development scenarios.](../figures/demand.png)

{{include docs/DATA_CARD.md shift=2 skip_title=1}}

## Forecast models
{{include docs/MODEL_CARD.md shift=2 skip_title=1}}

## Testing
{{include docs/TEST_PLAN.md shift=2 skip_title=1}}

# Part 3: Results
## How a claim was earned
![Data splits.](../figures/splits.png)

![The order of work.](../figures/method.png)

## Forecast accuracy
![Improvement over a moving average.](../figures/forecast_gain.png)

LightGBM was selected in 5 of 15 demand series. In 10 of 15, even the true arrival rate would cut the loss by less than 2%.

## One surge, step by step
![Target tracking and the predictive policy on the same surge.](../figures/surge.png)

Both policies run short when the surge begins, because nothing announced it. The predictive policy adds spares during the surge. Target tracking still holds more than 50 spares after it ends, and that is where the cost difference comes from.

## Final test
![All feasible scenarios.](../figures/final_changes.png)

![Validation and final test.](../figures/held_up.png)

![Share of the whole bill.](../figures/final_bill.png)

![Every policy on random surges.](../figures/surge_costs.png)

**What to be careful about**
- On random surges neither policy reached the 99% target: 98.54% for the conventional and 98.59% for the predictive policy.
- On combined effects the predictive policy ended just below the target, at 98.97%.
- The report's "cheaper" finding for the lasting jump depends on the calculation method and should not be relied on.
- The unseen pattern's saving belongs to one of the two predictive policies. The other saved under 1% as tuned.

## Safety
![Effect of the drift guard.](../figures/guard.png)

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

## Limitations
- Everything except the browser start-up times is simulated, with invented demand and assumed prices.
- Every seed comes from one demand generator, so the intervals cover chance differences and not wrong assumptions.
- Clients never retry, and one customer's behaviour does not affect another.
- The sensitivity check changes one assumption at a time and does not cover the decision interval.

## Real browser starts
Measured on one laptop (Apple M5, Chrome 159, headless), with 40 sessions of each kind in random order. Every session had its own process and empty profile, and loaded a small local page.

| Start | Median wait | 5th to 95th percentile | Ready within 1 s |
|---|---|---|---|
| Cold | 0.311 s | 0.252 to 0.441 s | 40 of 40 |
| Prewarmed | 0.041 s | 0.038 to 0.044 s | 40 of 40 |

The simulator assumes a 2 s median, which allows for a cloud service that also starts a machine or container. At laptop speeds, cold starts would already meet the 1-second target for this page. Measure real start-up times before paying for a warm pool. This is not a measurement of any provider.

## Running and watching it
A local API starts approved simulations, and a Grafana dashboard shows them live. Only the computer they run on can reach them.

![The dashboard during a simulated run.](../../images/dashboard.png)

The website at [browserpool.sharmajai.com](https://browserpool.sharmajai.com) replays a surge browser by browser, lets visitors try to beat the autoscaler, and holds every document.

## What comes next
1. Replay real demand logs, following the production readiness plan.
2. Optional: Docker packaging and a short demo recording.

# Part 4: The full record
## Development log
{{include docs/DEVELOPMENT_LOG.md shift=1 skip_title=1}}

## Experiments
{{include docs/EXPERIMENTS.md shift=1 skip_title=1}}

## Design decisions
{{include docs/DECISIONS.md shift=1 skip_title=1}}

## Plan for the final test
{{include docs/FINAL_TEST_PLAN.md shift=1 skip_title=1}}

{{landscape}}

## Full results: final test
{{include docs/results/final-test.md shift=1 skip_title=1}}

## Full results: sensitivity
{{include docs/results/sensitivity.md shift=1 skip_title=1}}

## Full results: forecasts
{{include docs/results/forecasts-development.md shift=1 skip_title=1}}

## Full results: conventional policies
{{include docs/results/baselines-development.md shift=1 skip_title=1}}

## Full results: predictive validation
{{include docs/results/predictive-validation.md shift=1 skip_title=1}}

## Full results: stress tests
{{include docs/results/predictive-stress.md shift=1 skip_title=1}}
