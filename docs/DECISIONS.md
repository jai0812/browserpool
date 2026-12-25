# Decisions

"Proposed" means awaiting Jai's review. Accepted entries are not rewritten; a later entry replaces them.

## ADR-001: Python 3.12 with uv
- **Status:** Accepted by Jai, 2026-12-21
- **Context:** The spec allows 3.11 or 3.12. Current NumPy and scikit-learn releases require 3.12 or later.
- **Decision:** Python 3.12, one `uv.lock`, a release-date cutoff, and dependencies added by phase. mypy is the type gate; Pyright is for editor use only.
- **Alternatives:** 3.11 with older packages; pip with a requirements file.
- **Consequences:** One supported Python version at first.
- **Revisit when:** a required package drops 3.12 or users need another version.

## ADR-002: Small purpose-built event queue instead of SimPy
- **Status:** Accepted by Jai, 2026-12-21. This departs from the suggested stack.
- **Context:** Results depend on an exact order for simultaneous events: cleanup, deadlines, boot-ready, arrivals, then control. The spec permits only one event engine. SimPy orders ties by a priority and then insertion order, and its own event types use two standard levels.
- **Decision:** Use Python's `heapq` with integer time and an explicit `(time, priority, sequence)` key.
- **Alternatives:** SimPy with custom scheduling priorities. It is well known and documented, but adds process events and makes the ordering less direct.
- **Consequences:** Ordering is easy to read and test, there is less overhead per event, and the engine could later run in a browser demo. We must verify the queue ourselves, using invariants and queueing theory.
- **Not yet verified:** the speed difference has not been measured.
- **Revisit when:** the event logic becomes hard to follow without process-style code.

## ADR-003: Compute demand forecasts once per trace
- **Status:** Accepted by Jai, 2026-12-21
- **Context:** Every policy replays the same demand, and the main forecaster uses policy-independent history.
- **Decision:** Forecast in causal batches and share the results across policies. Measure live inference time separately.
- **Alternatives:** Predict at every decision in every replay.
- **Consequences:** Much less repeated work. A test must prove that batch and step-by-step forecasts match.
- **Revisit when:** a model uses policy-dependent state.

## ADR-004: Static public website
- **Status:** Accepted by Jai, 2026-12-21. This is a scope addition requested by Jai.
- **Decision:** A static site, suitable for GitHub Pages, that explains the project and lets visitors explore saved, labelled results. Consider a small in-browser simulation as an extension.
- **Alternatives:** A hosted API that runs simulations for visitors, which would need abuse controls, hosting costs and maintenance.
- **Consequences:** Anyone can use it for free. Large custom runs still need the downloadable package.
- **Revisit when:** visitors need something the static version cannot do.

## ADR-005: Add q = 0.99 to the tuning candidates
- **Status:** Accepted by Jai, 2026-12-21
- **Context:** The spec's grid is 0.80, 0.90 and 0.95. The calculation in the Phase 0 plan suggests that this may be too low for a 99% target at low traffic.
- **Decision:** Add 0.99 before any tuning, with the same trial budget for every policy.
- **Alternatives:** Rely on larger safety buffers alone.
- **Consequences:** Extreme quantiles need more data, so calibration at 0.99 must be reported and may be poor.
- **Revisit when:** validation shows that it is unnecessary.

## ADR-006: The spec guides; validation decides
- **Status:** Accepted by Jai, 2026-12-21
- **Context:** Jai asked for sound engineering judgement instead of treating the original plan as inflexible. The priority is a credible ML infrastructure project with strong experimental validation.
- **Decision:** Agents may choose tools, structure and implementation details that differ from the spec, recording significant choices here. When effort is limited, validation comes before features.
- **Limits:** This does not relax the hard rules or invariants: publication, new installs, spending, honest reporting, held-out data and phase gates still need the same care and approvals.
- **Consequences:** Fewer pauses for routine choices. Changes affecting security, experiment validity, spend or scope still go to Jai.
- **Revisit when:** Jai wants tighter or looser control.

## ADR-007: Service targets use a denominator that no policy can change
- **Status:** Adopted under ADR-006, 2026-12-21; for Jai's review because it affects how results are judged
- **Context:** The spec leaves out requests canceled before they are ready. A slow policy gives clients more time to cancel, so it would lose more of its own failures from the count and look better than it is.
- **Decision:** A request counts towards a target if its client was willing to wait that long, which depends on the trace alone. For the 1-second target, only clients who would cancel within 1 second are left out. All cancellations are still reported.
- **Alternatives:** The spec's rule; counting every offered request.
- **Consequences:** Every policy is judged on exactly the same requests.
- **Revisit when:** clients are modelled as reacting to delay.

## ADR-008: Integer microseconds and exact accounting
- **Status:** Adopted under ADR-006, 2026-12-21
- **Context:** Rounding can reorder events that should be simultaneous, and small errors build up in long cost totals.
- **Decision:** Store times as whole microseconds. Compute time in a state as exit times minus entry times.
- **Alternatives:** Floating-point seconds; sampling the pool at intervals.
- **Consequences:** Known cases can be compared exactly. Field names end in `_us` instead of the spec's `_s`.
- **Revisit when:** sub-microsecond timing matters.

## ADR-009: Report the cost a policy adds above cold start
- **Status:** Accepted by Jai, 2026-12-21
- **Context:** The spec hopes for a cost reduction of at least 15% against the best conventional policy. Most cost is the sessions themselves, and no policy can avoid that. In the 13 development scenarios where the targets can be met, the best conventional policy costs 11% to 31% more than having no spare browsers. Put the other way, matching cold start's cost would save 10% to 24% of that policy's bill, and at least 15% in only five scenarios.
- **Decision:** Keep reporting total cost, and add "cost above cold start": the price paid for fast service, which is what a better controller can reduce. State any percentage target against that amount, and fix it before the held-out test.
- **Alternatives:** Keep a 15% target on total cost, which most scenarios cannot reach; or raise assumed idle prices until it can be reached, which would be tuning the problem to suit the answer.
- **Consequences:** Savings are measured where they can happen. Percentages of the smaller amount look larger, so both figures must always be shown together.
- **Limits:** Cold start is a reference, not a proven minimum. It serves slightly fewer requests, because some time out.
- **Revisit when:** the price assumptions change.

## ADR-010: Wide tuning ranges and equal budgets
- **Status:** Adopted under ADR-006, 2026-12-21
- **Context:** In the first comparison, every target-tracking option already met the service target in the easier scenarios. The search could not find cheaper settings, which overstated the cost of the baseline.
- **Decision:** Give each tuned policy 24 options whose range extends from failing the target to exceeding it. After each tuning run, check whether the chosen setting sits at the edge of its range.
- **Consequences:** Baselines are cheaper and harder to beat. The cheapest conventional policy changed in 8 of 13 scenarios.
- **Revisit when:** ranges are fixed for the final evaluation. Some choices still sit at an edge (see E03).

## ADR-011: Forecast smoothed counts, then round
- **Status:** Adopted under ADR-006, 2026-12-21
- **Context:** Most forecasts are for zero to ten requests. Quantiles of such small counts jump between whole numbers, which quantile regression handles badly, and coverage cannot be exactly 95%.
- **Decision:** Every model predicts quantiles of the count plus uniform random noise between 0 and 1 (Machado and Santos Silva, 2005). `to_counts` converts these into exact quantiles of the count. Loss is scored on whole requests, and coverage on the smoothed count.
- **Alternatives:** Raw counts, which makes calibration impossible to judge; or a fixed count distribution, which fails for bursty demand.
- **Consequences:** All models are treated alike, and a perfect forecast has perfect coverage. A test confirms this using the true rate.
- **Revisit when:** demand is large enough for rounding not to matter.

## ADR-012: Prefer the simplest model that is nearly as good
- **Status:** Adopted under ADR-006, 2026-12-21, before any model was scored
- **Decision:** For each demand pattern, choose on tuning data the simplest model whose loss is within 1% of the best. Compare against `ewma`, which the target-tracking policy already uses.
- **Consequences:** LightGBM is used only where it earns its place, currently 5 of 15 demand series.
- **Revisit when:** Phase 4 shows how forecast loss translates into cost and service.

## ADR-013: Leave occupancy forecasts to Phase 4
- **Status:** Adopted under ADR-006, 2026-12-21
- **Context:** The spec also describes forecasts of how many browsers will be busy. Only the optional policy P7 needs them.
- **Decision:** Build them with P7, if it is built.
- **Consequences:** Phase 3 covers arrivals only.

## ADR-014: Predictive policies change only the demand estimate
- **Status:** Adopted under ADR-006, 2026-12-23, before any predictive policy was scored
- **Decision:** P5 uses the same formula, lead time and planner as target tracking, with a model's expected demand in place of the moving average. P6 uses a forecast quantile. Both interpolate between forecast horizons to the exact lead time.
- **Alternatives:** Round the lead time up to the next horizon, as the spec suggests. That would cover 30 seconds instead of about 23 and make the predictive policies hold more spares for reasons unrelated to forecasting.
- **Consequences:** A difference in cost between P5 and P3 comes from the forecast. P9 (`true_rate`) uses the same formula with the hidden true rate, so it shows how much a better forecast of the average could gain with this controller. It is not a proven optimum.
- **Revisit when:** a controller with a different structure is tested.

## ADR-015: Two stand-ins for a forecast that cannot be trusted
- **Status:** Adopted under ADR-006, 2026-12-23
- **Context:** At first, one cautious stand-in covered every problem. After a lasting change in demand it cost 28% more at equal service than using the slightly worse forecast.
- **Decision:** If a forecast is missing, invalid or more than two minutes old, use target tracking with extra reserve. If a working model has done over 5% worse than a moving average during the last two hours, use target tracking with the same reserve, until the model is at least as good again.
- **Consequences:** With a working model the guard costs nothing measurable, and it saved 11% after a lasting drop. With a model that cannot follow demand, it kept service at 99.6% where it would have been 86.4%.
- **Limits:** The thresholds were set once and not tuned. The change was made on development data, before the validation seeds were used.

## ADR-016: Leave out P7 and the direct quantile trees
- **Status:** Adopted under ADR-006, 2026-12-23
- **Context:** P7 would add a forecast of how many browsers are busy. Each browser serves one session and never returns to the pool, so a busy browser adds no future supply. Occupancy matters only near the capacity limit. `tree_quantile` takes several times longer to train than `tree_poisson` and was no cheaper in development.
- **Decision:** Build neither into the main comparison. `tree_quantile` stays available.
- **Revisit when:** scheduling near the capacity limit becomes a goal.

## ADR-017: How the final test turns results into claims
- **Status:** Accepted by Jai, 2026-12-24, before any held-out data was read, with the [final test plan](FINAL_TEST_PLAN.md)
- **Context:** Policies tuned to the same target still end up at slightly different service, so a saving can come from serving less. Ten seeds are few, and the usual percentile bootstrap gives intervals that are too narrow for so few: in a simulation with ten normally distributed values, its 95% intervals held the truth 89.7% of the time, against 95.2% for Student's t.
- **Decision:** Claim a saving only if it holds both as tuned and at equal service. Use Student's t intervals over whole seeds, wider for the three primary scenarios. Keep the 15% goal against cost above cold start.
- **Alternatives:** The spec's bootstrap over seeds, for the reason above; one comparison alone, which either hides differences in service or relies on interpolation.
- **Consequences:** Some real savings may be reported as "no clear difference". A test confirms that the intervals cover a known effect as often as stated, for normally distributed changes.
- **Limits:** If changes between seeds are far from normal, coverage could be lower. The report's data allows this to be checked.

## ADR-018: The timetable learns from the days just before the test
- **Status:** Accepted by Jai, 2026-12-24, with ADR-017
- **Context:** The timetable learned from days 0 to 28. That was right for replays starting on day 28, but the final test starts on day 45. A 17-day-old timetable against models that retrain daily would have flattered forecasting, most of all after the jump on day 30.
- **Decision:** Learn from the 28 days just before each test, as the models do.
- **Consequences:** The conventional baseline is as strong as it can fairly be. Earlier results are unaffected.

## ADR-019: How the sensitivity check changes one assumption at a time
- **Status:** Decided under ADR-006 on 2026-12-24, before any result; for Jai's review
- **Context:** A saving found under one set of invented prices and start-up times may be an accident of them. Changing an assumption without care can also favour one side.
- **Decision:** Retune every policy for every condition. Tell every policy the usual slow-boot time of that condition, because the timetable plans with it and an operator would know it. Scale fleet limits with traffic and session length. Work out other prices from recorded hours and launches, because no policy sees prices.
- **Alternatives:** Keep one tuning throughout, which mixes robustness with poor tuning (reported separately); replay every price, which would give the same numbers more slowly.
- **Consequences:** Saved forecasts are now identified by the demand they describe, so conditions with the same demand share them. Older saved forecasts are rebuilt if needed.

## ADR-020: A small local service, and a website without a server
- **Status:** Decided under ADR-006 on 2026-12-25; for Jai's review
- **Context:** The project needs something people can see working, without risk or running costs.
- **Decision:** The API runs one simulation at a time in a thread, accepts only listed scenarios and typed settings, and listens on this computer only. A watcher outside the policy exports metrics and cannot change a decision. Grafana and Prometheus run directly, without Docker. The website is one static file whose numbers are read from the published tables. Its challenge uses replays worked out beforehand.
- **Alternatives:** Docker Compose, which needs a large installation and remains possible later; separate worker processes, which add clean-up risks for no gain with one run at a time; a second simulator in JavaScript, which would need its own verification.
- **Consequences:** Canceling takes effect at the next simulated decision, so it cannot interrupt model training. Time spent on model inference is not exported, because forecasts are prepared before a replay (ADR-003). The API pages that load scripts from the internet are off.

## ADR-021: A generated website and a public copy of the code
- **Status:** Approved by Jai on 2026-12-25. Replaces the website part of ADR-020
- **Context:** Companies will want to see the autoscaler work, read the evidence and run the code. The private repository also holds personal planning notes.
- **Decision:** A script builds the site from the documents and result tables, so rebuilding it publishes later updates. The opening animation replays recorded simulator output. A second script writes a public copy with the same code and tests, without the planning files or old history. GitHub Pages hosts the site.
- **Alternatives:** A web framework, which adds packages for no visible gain; running the simulator in the browser, which would need separate verification; making the private repository public, which would require rewriting its history.
- **Consequences:** The public copy must be exported again after each change. The replay shows one surge from development data and is an illustration, not evidence.
