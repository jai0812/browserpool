# Experiments

The held-out test data was opened once, on 2026-12-24, for the final test at the end of this page. Everything before it used development data.

Every run used as evidence is recorded here, including failures. Copy this template:

```text
ID and date:
Hypothesis, and what would disprove it:
Config, trace checksum, seeds, split:
Command and code version:
Hardware and runtime:
Outcome (run ID):
Interpretation and limits:
Next step:
```

## E01: Simulator verification (2026-12-21)
- **Hypothesis:** The engine matches independent answers. Any difference in the exact checks, or more than four standard errors from Erlang C, would disprove it.
- **Command:** `make test-theory` and `make test-deep`
- **Outcome:** All exact checks matched and the Erlang C comparison was within tolerance. An earlier deep search found a real bug: after a host failure, an interrupted request waited although a browser was idle on another host. The bug was fixed and given its own test. The deep search was then repeated and all 48,000 cases passed.
- **Limits:** See "Not covered" in the [test plan](TEST_PLAN.md).

## E14 (part 1): Engine speed (2026-12-21)
- **Question:** Can the full experiment run on this laptop?
- **Command:** `make benchmark`, using scenario W02 with seed 11, on an Apple M5 with 10 cores and 16 GB memory
- **Kind of number:** measured locally, one run per case

| Case | Requests | Time | Requests per second | Peak memory |
|---|---|---|---|---|
| Generate 56 days at 1 request/s | 4,007,277 | 0.33 s | | 396 MB |
| Replay 1 day, no warm pool | 77,760 | 0.44 s | 176,000 | 109 MB |
| Replay 1 day, 60 kept warm | 77,760 | 0.40 s | 193,000 | 107 MB |
| Replay 11 days at 0.2 requests/s, no warm pool | 167,796 | 1.13 s | 149,000 | 168 MB |
| Replay 11 days, 60 kept warm | 838,042 | 4.44 s | 189,000 | 590 MB |
| Six 1-day replays at once | | | 751,000 in total | |

- **Interpretation:** The largest design in the Phase 0 plan, about 1.28 billion requests, would take roughly 28 minutes of replay time with six workers. It no longer needs to be reduced for speed.
- **Limits:** This is an estimate from short runs with a trivial policy. Forecasting, tuning, other scenarios and saving results will add time.

## E03 (development): Conventional policies (2026-12-21)
- **Purpose:** Check that the baselines are strong and fairly tuned. This is development evidence, not a final result.
- **Command:** `browserpool compare --config configs/experiments/baselines-development.yaml`
- **Design:** 14 scenarios; 24 settings for each of four tuned policies, plus cold start. Tuned on seed 11, then the chosen setting was replayed on seeds 17 and 23. Days 28 to 32, after 28 training days. Held-out seeds and days were not used.
- **Kind of number:** simulated, with assumed prices
- **Results:** [results/baselines-development.md](results/baselines-development.md)

**What it shows**
1. Cold start serves only 4% to 13% of requests within 1 second, and about 97% to 99% by the deadline outside the capacity-limited scenario.
2. No conventional policy wins everywhere. The timetable was cheapest in seven scenarios, mostly those with regular demand. Target tracking was cheapest in four, reactive in one (random surges) and a fixed pool in one (constant demand).
3. In W12, where demand exceeds capacity, no policy came close to the target. That is a capacity limit, not a control problem.
4. Settings that met the target in tuning sometimes missed it narrowly on new seeds, in three cases: target tracking in W04 (98.92%) and W09 (98.98%), and the fixed pool in W06 (98.57%). Final results must report such misses.

**First attempt, kept for the record:** a narrower search with 12 settings per policy made target tracking look cheapest in 12 of 13 scenarios. That came largely from ranges that were too narrow. See ADR-010.

**Limits**
- One tuning seed and two evaluation seeds. There are no confidence intervals, and small cost differences should not be read as real.
- Days 28 to 32 contain no W11 incidents, W13 telemetry gaps or weekend. These rows mostly repeat normal conditions.
- Some chosen settings are still at the edge of their range: `low_ready` 0.1 for the reactive policy in nine scenarios, a 60 or 900 second `half_life_s` for target tracking in 13, `safety` 4 for target tracking in W06, and `scale` 1.6 for the timetable in W04.

## E10 (first look): Behaviour during boot failures (2026-12-21)
- **Design:** W11, seed 11, days 0.40 to 0.62, using `browserpool simulate`. This covers two hours in which boots take three times as long and 30% fail, then a host failure. The settings were picked by hand.

| Policy | Within 1 s | By deadline | Cost (USD, simulated) |
|---|---|---|---|
| Cold start | 10.5% | 88.1% | 7.79 |
| Fixed, 8 spare | 99.0% | 99.9% | 10.15 |
| Reactive | 99.8% | 100.0% | 10.73 |
| Target tracking | 99.3% | 99.9% | 10.11 |

- **Interpretation:** Spare browsers absorbed most of the incident. Target tracking lengthens its lead time when it sees slow boots.
- **Limits:** One seed and about 3,500 requests. This is a check of behaviour, not a ranking. The timetable policy was left out because its training days come later.

## E02 (development): Forecast benchmark (2026-12-21)
- **Question:** Do learned models forecast demand better than a moving average, and are their uncertainty levels honest?
- **Set before any scores were seen:** the baseline (`ewma`), the main horizon (30 seconds), and the 1% rule for preferring simpler models.
- **Command:** `browserpool forecast-study --config configs/experiments/forecasts-development.yaml`
- **Design:** 14 scenarios, giving 15 demand series because W08 has two browser types. Settings were tuned on seed 11, days 28 to 38, with up to 8 per model. Models were then fitted on seeds 17 and 23, days 0 to 28, and scored on days 38 to 45. Intervals resample 14 whole seed-days.
- **Kind of number:** simulated. Run `8ebb2e2706b7`, 8.5 minutes with 8 processes.
- **Results:** [results/forecasts-development.md](results/forecasts-development.md)

**What it shows, 30 seconds ahead**
1. **On smooth demand there is almost nothing to gain.** In 10 of 15 series, even knowing the true arrival rate would cut loss by less than 2% compared with the moving average. The rest is pure chance.
2. **LightGBM helps where demand has sharp structure:** random surges (19%), clustered bursts (14%), the combined scenario (9.5%), scheduled batches (5%) and quiet nights (4%). It was chosen in these five series only.
3. **Simple models won elsewhere:** the seasonal average in seven series, a constant in two and the moving average in one.
4. **Learned models failed after a lasting change.** In W05 they were 9% to 20% worse than the moving average. The selection rule avoided them there.
5. **Predicting levels directly (M5) was no better than M4**, which predicts the average and adds a measured spread.
6. **Longer horizons gain more** on predictable patterns: 11% for batches and quiet nights at 120 seconds.
7. **Uncertainty levels were close to honest.** Averaged over series, the LightGBM models' 95% level was off by 0.6 to 0.8 points before calibration and 0.2 after.
8. **Calibration can hurt.** It raised the seasonal average's total loss by 5%, mostly because of W05, where the calibration days straddled the change.

**Changed after the first full run:** the regression model's zero-penalty setting did not converge, so it was replaced with a very small penalty. This changed 16 of its 240 scores; all other scores were identical.

**Limits**
- Lower forecast loss does not prove lower cost. That is the question for Phase 4.
- Models were not retrained after day 28. Regular retraining would probably help in W05 and has not been tested.
- Two judging seeds. Intervals from 14 days are slightly too narrow.
- Demand is synthetic, and its patterns are ones that these features can describe.

## E14 (part 2): Forecast speed (2026-12-21)
- **Command:** `python scripts/benchmark_forecast.py`, scenario W14, measured locally on the same laptop
- **Outcome:** one prediction takes 0.11 ms or less at the 95th percentile for every model tested. The controller decides every 15 seconds.
- **Limits:** This excludes building the inputs for a single live decision. In batch, inputs for 218,881 moments took 0.07 s. Training took 5 to 6 s on average for each LightGBM model, with other work running.

## E03 (validation): Predictive against conventional policies (2026-12-23)
- **Question:** Do policies that act on forecasts cost less than the best conventional policy at the same service targets?
- **Command:** `browserpool compare --config configs/experiments/predictive-validation.yaml --workers 8`
- **Design:** 14 scenarios, days 28 to 32, 24 settings per tuned policy. Tuned on seeds 11, 17 and 23; judged on seeds 31, 37, 41 and 43, which nothing had used before. The plan was written before those seeds were replayed. In each scenario, one conventional and one predictive policy were picked on the tuning seeds alone.
- **Kind of number:** simulated, with assumed prices. Run `984841e92ed0`, 7,546 replays, 47 minutes with 8 processes.
- **Results:** [results/predictive-validation.md](results/predictive-validation.md)

**What it shows.** Changes are in cost above cold start (ADR-009), with total cost in brackets.
1. **Forecasts pay off where demand has sharp structure:** random surges -36.5% (total -6.3%), scheduled batches -13.5% (-2.4%), combined scenario -13.1% (-2.1%). All four seeds agree closely in each case.
2. **They make almost no difference in eight scenarios:** between -0.2% and +1.8%. There, knowing the true rate would not help much either, so better forecasts are not the way to save money.
3. **Clustered bursts: no confirmed gain.** The predictive policy cost 4.5% more and served 99.45% rather than 99.06%. At equal service on the tuning seeds it was about 19% cheaper, but its settings were too coarse to land there.
4. **Lasting jump: no clear gain.** The 3% saving came with lower service (99.05% rather than 99.33%).
5. **Room remains** in clustered bursts and the combined scenario. With the true rate, cost above cold start would be 55% and 38% lower than target tracking.
6. **Over capacity (W12):** no policy met the targets.
7. **P5 and P6 are equally good.** The simpler P5 is enough.

**Limits**
- In W04 the conventional policy itself missed the target slightly (98.96%), so the saving there did not come from worse service.
- Four seeds and four days each, with no confidence intervals. The held-out test will use ten seeds.
- The spec's goal, a 15% saving, was reached only on random surges.
- Demand patterns are synthetic, and the models' inputs suit them.
- Days 28 to 32 contain no W11 incidents or W13 metric gaps. E10 covers those.

**Development run:** seeds 17 and 23, with an earlier drift guard, gave the same overall picture. See [results/predictive-development.md](results/predictive-development.md) (run `346fd955557b`).

## E10: Drift, lost metrics and incidents (2026-12-23)
- **Commands:** `browserpool compare` with `predictive-stress.yaml`, `predictive-ablation.yaml` and `predictive-broken-model.yaml`
- **Kind of number:** simulated, development seeds. Stress run `bc23e86c61be`.
- **Results:** [results/predictive-stress.md](results/predictive-stress.md)

| Situation | Outcome |
|---|---|
| Slow, failing boots and a lost host | Same cost as the timetable, with better service (99.52% against 99.17%) |
| Counts missing for two hours a day while demand climbs | 12% dearer than the timetable, with better service (99.45% against 99.15%). At equal service, about 2% dearer. A timetable needs no live counts |
| Lasting drop or jump in demand | Within 1% of target tracking |
| Model that cannot follow a jump (reserve 1) | 86.4% of requests within 1 second without the guard, 99.6% with it |

**First guard, corrected:** handing over to a cautious policy after drift cost 56.32 at equal service, against 43.85 with no guard (W05, two seeds). Handing over with the same reserve costs 43.56 (ADR-015).

**Daily retraining** changed cost at equal service by less than 1% in every scenario when the guard was on. Without the guard, it saved 6% after a lasting drop and cost 2% more after a lasting jump.

**Limits:** Comparisons at equal service are interpolated on the seeds used for tuning. The stress scenarios use default model settings.

## E03 and E09: Rehearsal of the final test (2026-12-24)
- **Question:** Does the final test run correctly from start to finish, and does its analysis answer the question? This is not evidence about the policies.
- **Command:** `browserpool final-test --workers 8`
- **Design:** The [final test plan](FINAL_TEST_PLAN.md) on seeds 31, 37, 41 and 43, days 34 to 45, with the falling-demand stress test standing in for the unseen family.
- **Outcome:** 1,608 replays in about 31 minutes. Run `final-test-rehearsal-3edb62f7d5a8`.
- **Problem found:** On one random-surge seed, overlapping surges reached 1,215 requests in a minute. No policy could serve 99% within 1 second there, so the equal-service comparison had no answer. Two analysis rules were added; no policy or setting changed.
- **Results:** [results/final-test-rehearsal.md](results/final-test-rehearsal.md) was made from the same saved replays with the final rules. The report saved with the run uses the earlier ones.
- **Next step:** Jai approves the plan. The real run has ten seeds and should take 70 to 90 minutes.

## E03 and E09: Final test (2026-12-24)
- **Question:** On demand that nothing has seen, does a policy that acts on forecasts cost less than the best conventional policy, without worse service?
- **Plan:** [FINAL_TEST_PLAN.md](FINAL_TEST_PLAN.md), approved by Jai before the data was opened. Nothing was changed afterwards.
- **Command:** `browserpool final-test --workers 8 --open-held-out`
- **Design:** seeds 101 to 110 (W15: 201 to 205), days 45 to 56, settings frozen in Phase 4.
- **Kind of number:** simulated, held-out, assumed prices. Run `final-test-held-out-5146c13645b4`: 3,885 replays of 145 demand traces in 97 minutes on an Apple M5.
- **Results:** [results/final-test.md](results/final-test.md), the unedited report

**Primary claims** (98.3% intervals; negative means that the predictive policy was cheaper)

| Scenario | As tuned | At equal service | Total cost | Finding |
|---|---|---|---|---|
| W04 random surges | -36.6% (-36.8 to -36.5) | -37.9% (-41.4 to -34.4) | -6.3% | Cheaper, 15% goal met |
| W14 combined | -13.8% (-14.5 to -13.2) | -10.5% (-11.4 to -9.6) | -2.3% | Cheaper, goal missed |
| W03 scheduled batches | -10.1% (-10.6 to -9.6) | -9.4% (-9.9 to -8.8) | -1.8% | Cheaper, goal missed |

**Exploratory findings** (95% intervals)
- **Unseen family (W15):** 35.9% cheaper as tuned and 18.4% cheaper at equal service. The second figure is the fairer one, because the general settings gave both policies more service than the target. The other predictive policy, P5, was only 0.8% cheaper than target tracking as tuned, so this result belongs to P6 with its general setting.
- **Clustered bursts (W06):** 4.7% dearer as tuned, with better service; 14.2% cheaper at equal service.
- **Quiet nights (W10):** dearer, by 0.8% as tuned and 2.8% at equal service.
- **Seven scenarios** (W01, W02, W07, W08, W09, W11, W13): practically the same.
- **Lasting jump (W05):** "cheaper" under the plan's rule, but not a saving to rely on. As tuned it was 6.4% cheaper with less service (99.48% against 99.66%). At equal service the difference was -0.2%.
- **Over capacity (W12):** no policy met the targets, so no claim is made.
- **All 13 feasible known scenarios, equally weighted:** 4.8% cheaper (4.7% to 4.9%).

**Checks after the run**
- Separate code that imports nothing from the project recalculated every change, interval and service level from the saved rows, and all of them matched. The first version gave a different equal-service figure for W08, because it interpolated along wasteful settings. Using only settings that no cheaper one beats, it agreed.
- All policies saw identical demand on every seed, all settings matched the frozen file, and the code did not change between opening the data and writing the report.
- **Added after the results were known:** repeating the equal-service comparison with straight-line interpolation leaves the primary and W15 findings unchanged. It changes W05 to +0.3%, so that finding depends on the method.

**Limits**
- **Service below target:** on W04 neither policy reached 99% within 1 second (98.54% and 98.59%), and three of ten seeds were compared at the conventional policy's own service. On W14 the predictive policy ended just below the target (98.97%), within the drop allowed by the plan.
- Intervals cover differences between seeds only. All seeds share one demand generator, one set of prices and one boot model.
- The test starts after the W05 and W09 changes, so it says nothing about the moment of change (see E10).

**Next step:** check how the savings change with prices, boot times and traffic, on development data.

## E08: Sensitivity to prices, start-up times, sessions and traffic (2026-12-24)
Design, written before any of these replays:
- **Question:** Do the savings, and the lack of savings on smooth demand, survive other assumptions?
- **Plan:** [configs/sensitivity.yaml](../configs/sensitivity.yaml). One thing changes at a time.
- **Data:** W02, W03, W04 and W14; tuning seeds 11, 17 and 23, evaluation seeds 31, 37, 41 and 43, days 28 to 35. All were used in Phase 4, so this shows how results move, not new proof that they hold.
- **Method:** every policy is retuned for each condition with the same 24 settings. The cheapest conventional and predictive policies are then compared by the rules of the final test. The settings frozen in Phase 4 are replayed too, to show what happens when conditions change and nobody retunes.
- **A saving survives** a condition if both intervals lie below zero there.
- **Expected:** percentages hardly move with prices; slower starts and more traffic help forecasts on random surges, because the pool must cover a longer or larger surge; W02 stays practically the same.
- **Not covered:** the decision interval, because forecasts are made for 15-second steps; combinations of changes. Boot failures and limited capacity were covered by E10 and W12.

Results:
- **Command:** `browserpool sensitivity --workers 7`
- **Kind of number:** simulated, development data, assumed prices. Run `sensitivity-959f500cedb6`: 16,664 replays of 140 demand traces in 3 hours 9 minutes on an Apple M5.
- **Report:** [results/sensitivity.md](results/sensitivity.md), unedited

| Scenario | Saving survives (of 11 changes) | As tuned, across changes | Where it does not survive |
|---|---|---|---|
| W14 combined | 10 | -8.0% to -30.2% | A quarter of the traffic: equal-service interval reaches +0.8% |
| W03 scheduled batches | 9 | -0.0% to -21.7% | 10 s starts: equal service not reached. A quarter of the traffic: no saving as tuned, 6.0% at equal service |
| W04 random surges | 3 | -8.0% to -55.8% | Six changes: equal-service interval includes zero. 10 s starts and four times the traffic: equal service not reached |
| W02 daily cycles | – | -2.6% to +4.7% | Practically the same in 7 changes, dearer in 3 (3 s and 10 s starts, four times the traffic), cheaper in 1 (a quarter of the traffic) |

**What it shows**
1. **Prices hardly matter to the percentages,** as expected. As tuned, W04 stays between -33.7% and -37.6%, W03 between -10.8% and -11.5%, and W14 between -9.0% and -10.7%. The share of the total bill does change: on W04 it runs from -2.7% to -10.8%.
2. **Batches and combined demand are robust** to most changes. The 15% goal was met there only with four times the traffic.
3. **Random surges are not confirmed by the rule set beforehand,** even under the usual assumptions (equal service: -30.7%, interval -64.8% to +3.5%). As tuned, the predictive policy was cheaper in all 11 changes.
4. **On smooth demand, forecasting can cost more.** The expectation that W02 would stay practically the same failed in 4 of 11 changes.
5. **Settings must be retuned when conditions change.** With the Phase 4 settings and a quarter of the traffic, the predictive policies served only 95.8% to 97.8% within 1 second. With 10 s starts they were dearer on W02, W03 and W14.

**Compared with the expectations:** prices behaved as expected. Four times the traffic helped forecasts on random surges as tuned (-55.8%). Slower starts helped at 3 s (-44.7%) but not at 10 s (-32.0%), where cold start is a poor reference. W02 did not always stay the same.

**Looked at after the results were known:** the wide W04 interval comes from one of the four seeds. On seed 43, overlapping surges nearly fill the pool, and both policies reach 99% only at the largest reserve tried, where they cost the same (+1.2%). The other three seeds save 37.4% to 45.3%. The rule and the finding were not changed.

**Checks:** separate code that imports nothing from the project repeated the choice of policies and recalculated all 48 comparisons from the saved rows. All matched. Every policy saw identical demand, and the code did not change during the run.

**Limits**
- Four evaluation seeds that Phase 4 had already used, so this shows how results move and is not new proof.
- With 10 s starts and with four times the traffic, some reserves were tuned to the edge of the range tried (‡ in the report).
- Where cold start served under 95% by the deadline († in the report), percentages are understated.

## E12: Real browser starts (2026-12-25)
Design, written before measuring:
- **Question:** On this Mac, how long does a request wait for a new Chrome process, and for one that was started earlier?
- **Method:** 40 cold and 40 prewarmed sessions in pairs, in random order, one browser at a time. Every session has a new process and an empty profile, loads one page owned by the project and is then destroyed. Three discarded starts first bring Chrome into the disk cache.
- **Expectation:** Prewarmed is much faster. A cold start on a fast laptop is probably well under the 2 s median assumed in the simulator, because no virtual machine or container has to start.
- **Limits, known beforehand:** One computer, headless, a tiny page and no load from other browsers. It says nothing about any cloud provider, and the simulator's assumptions will not be changed to fit it.

Results:
- **Command:** `browserpool browser-demo` (exit 0)
- **Kind of number:** measured locally: Apple M5 on battery power, Chrome 159.0.8154.113
- **Report:** [results/browser-starts.md](results/browser-starts.md)

| Condition | Median wait | 5th to 95th percentile | Ready within 1 s |
|---|---|---|---|
| Cold | 0.311 s | 0.252 to 0.441 s | 40 of 40 |
| Prewarmed | 0.041 s | 0.038 to 0.044 s | 40 of 40 |

**What it shows**
1. Both expectations held. Prewarming removed about 0.27 s, nearly all of it the time to start and connect to the process.
2. On this computer, cold starts already meet the 1-second target for this easy test. A warm pool is worth its cost only where starts are much slower, as the simulator assumes.
3. Whoever uses these results should measure their own start-up times first. E08 tested 1, 3 and 10 seconds, but nothing as fast as this.

**Checks:** no browser process was left after the run. A try-out with two sessions of each kind came first and is not included.

**Limits:** also, starting and connecting could not be timed separately, and processor and memory use were not recorded.
