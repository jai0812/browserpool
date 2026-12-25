# Progress report: 25 December 2026

Phases 0 to 3 were completed on 21 December and Phase 4 on 23 December. Phase 5, with the final test and a check of other assumptions, was finished on 24 December. Phase 6 and the Phase 7 website were built on 25 December. This page explains what was built, what it showed and what comes next. For full detail, follow the links.

## The idea in one minute
Cloud browsers take seconds to start, so providers keep some running in advance. Too few means slow service, and too many wastes money. This project asks whether predicting demand gives a better balance than reacting to it.

To answer that fairly, three things are needed: a simulator that can be trusted, strong conventional policies to compete against, and forecasts that never see the future. Those came first. Phase 4 then put them together.

## Phase 0: foundations
- Turned the project plan into working rules, ten short task guides and a list of design decisions.
- Set up a locked Python environment with automatic format, lint, type and test checks.
- Broke each check on purpose to confirm that it fails when it should.

## Phase 1: the simulator
- **Built:** a demand generator with 14 scenarios, and a simulator covering browser start-up, queues, deadlines, failures, host limits and cost.
- **Checked against outside answers:** a textbook formula (exact match) and queueing theory (within sampling error).
- **Found and fixed four bugs.** The most interesting: after a host failure, an interrupted request waited although a browser was idle on another host. Only a deep random search found it, so that search now runs at the end of every phase.
- **Changed from the plan:** requests that customers cancelled are not simply left out of the score. Leaving them out would reward slow policies, because slower service gives people more time to cancel. See ADR-007.

## Phase 2: conventional policies
- **Built:** five policies, a fair comparison tool and a command line.
- **Learned:** no single policy wins everywhere. A learned timetable was cheapest in 7 of the 13 scenarios where the target could be met, target tracking in 4, and the reactive policy and a fixed pool in 1 each.
- **Corrected:** the first search tried too narrow a range of settings and made these policies look too expensive. Widening it changed the cheapest policy in 8 scenarios and made the competition tougher.
- **Decided:** savings will be measured against the cost above keeping no spare browsers, because most of the total bill is unavoidable. See ADR-009.

## Phase 3: forecasting
- **Built:** 31 inputs based only on past demand, seven models from a constant to LightGBM, and checks on how honest their uncertainty is.
- **Learned:** LightGBM cut forecast error by 4% to 19% on surges, bursts, batch jobs and quiet nights. On smooth demand, even perfect knowledge of the true rate would gain less than 2%.
- **Weakness found:** when demand jumped and stayed high, every learned model did worse than a moving average.
- **Consequence:** LightGBM is used only where it clearly helps, in 5 of 15 demand series.

## Phase 4: acting on forecasts
- **Built:** two predictive policies, daily retraining, a safe fallback and a guard that notices when a model has gone wrong.
- **Learned:** on four new random seeds, forecasts cut the cost a policy can influence by 36% on random surges and by about 13% on batch jobs and combined demand. The total bill fell by 2% to 6%.
- **Just as important:** in eight of the 13 feasible scenarios they made almost no difference. A moving average or a timetable is enough there.
- **Corrected:** the first guard was too cautious and cost more than having none. It now switches to a conventional policy with the same reserve.
- **Surprise:** a worse forecast does not always cost more. After a lasting jump, the models' larger errors barely changed the bill.

## Phase 5: the final test
- **How it worked:** the policies, settings, savings goal and rules for claims were fixed in a [written plan](FINAL_TEST_PLAN.md) and rehearsed. Then the locked data was opened once: ten new random seeds, later days and one new demand pattern.
- **Learned:** the Phase 4 savings held. The avoidable cost fell by 37% on random surges, 14% on combined demand and 10% on batch jobs, with intervals that rule out chance differences between seeds.
- **Goal:** the 15% target was met on random surges, and missed on the other two main scenarios.
- **New pattern:** 18% cheaper at the same service, without any tuning for it.
- **Just as important:** seven of the other ten feasible scenarios were practically the same, and quiet nights cost slightly more.
- **Checked twice:** separate code recalculated the results from the saved data and agreed. See the [full report](results/final-test.md).

## Phase 5: do the savings survive other assumptions?
- **How it worked:** one assumption changed at a time, on development data, and every policy was tuned again.
- **Mostly yes for batch jobs and combined demand:** the savings survived 9 and 10 of 11 changes.
- **Less certain for random surges:** forecasting was cheaper in all 11 changes with the tuned settings, but only 3 passed the stricter rule. One of the four random seeds had surges that nearly filled the pool.
- **Prices hardly mattered** to the percentages.
- **On smooth demand, forecasting sometimes cost more,** with slower starts or four times the traffic.
- **Lesson:** settings must be tuned again when conditions change. Old settings missed the service target when traffic fell. See the [full table](results/sensitivity.md).

## Phase 6: something to run and watch
- **Real browsers:** on this laptop, a cold Chrome start took 0.31 s and a prewarmed one 0.04 s. The simulator assumes 2 s, because cloud services may also have to start a machine. Anyone using these results should measure their own start-up time first. See [the measurement](results/browser-starts.md).
- **Local API:** starts approved simulations and returns their results. Only the computer it runs on can reach it.
- **Dashboard:** Grafana shows demand, forecasts, browsers, waiting times and cost while a simulation runs.

## Phase 7: website
- A recorded surge shows both autoscalers side by side, browser by browser.
- Visitors can try to beat the autoscaler, size their own pool, and explore the results and assumptions.
- It covers the daily timeline, the challenges, questions a company would ask, and every document and report.
- Its address is [browserpool.sharmajai.com](https://browserpool.sharmajai.com).

## In numbers
| Measure | Value | Kind |
|---|---|---|
| Tests | 341 passed, 0 failed, 0 skipped | Measured |
| Random workloads checked | 48,000 | Measured |
| Replays in the Phase 4 comparison | 7,546 | Simulated |
| Replays in the final test | 3,885 | Simulated |
| Replays in the sensitivity check | 16,664 | Simulated |
| Demand scenarios | 14, plus 3 stress tests | – |
| Policies | 5 conventional, 2 predictive | – |
| Forecast models | 7, plus calibration | – |
| Recorded design decisions | 21 | – |
| Simulator speed | about 150,000 to 190,000 requests per second | Measured on an Apple M5 |

## What is not proven yet
- That savings on random surges hold at strictly equal service under other assumptions. The final test showed them under the usual ones.
- That any of this applies to real traffic.

## Next
1. Replay real demand logs, following the [production plan](PRODUCTION_READINESS.md).
2. Optional: Docker packaging and a short demo recording.
