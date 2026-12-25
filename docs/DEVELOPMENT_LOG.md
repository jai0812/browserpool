# Development log

Newest entry first. Entries record work that happened, including problems.

## 2026-12-25: Code download and who the project is for
- **Goal:** Let anyone get the code without GitHub knowledge, and explain in plain words who would benefit.
- **Decisions by Jai:** Describe the project as machine learning infrastructure, and publish the change when its checks pass.
- **Changed:** Added a ZIP download and a "Who it's for" section to the website. The ZIP comes from the public repository, so it always matches the published code. Shortened one website heading.
- **Research results:** Unchanged. The example savings apply the final test's percentages to a $1 million bill and are not a forecast for any company.

## 2026-12-25: A full project website and a public code copy
- **Goal:** Show the autoscaler visually, with the results, timeline, challenges, system design and all documents in one place.
- **Decisions by Jai:** Approved publishing when checks pass, a public repository with the code, the address browserpool.sharmajai.com, a plain statement about AI assistance, and the Archivo font (SIL Open Font License).
- **Changed:** Replaced the single-page site. Added a recorded surge from the real simulator, five diagrams, a sizing calculator, web versions of every document, a [production readiness plan](PRODUCTION_READINESS.md) and a script that prepares the public copy (ADR-021).
- **Tests:** 341 passed, 0 failed, 0 skipped. Two new tests build the site, follow every internal link, and look for private files in the public copy.
- **Problems found:**
  - The first version hid the BrowserPool lane below the first screen.
  - Two flowcharts and a table were cut off at some sizes.
  - A review found no instructions for running the project, no statement of prices and no definition of the ordinary autoscaler. All three were added.
- **Research results:** Unchanged. The replay uses development data and settings chosen earlier.
- **Not done:** Tests on Linux or Windows, and checks of the site in browsers other than Chrome.

## 2026-12-25: Local API, dashboard, real browsers and website
- **Goal:** Finish phases 6 and 7 with the recommended scope.
- **Decisions by Jai:** Approved 14 Python packages, Prometheus 3.17.0, Grafana 13.4.0 and its Prometheus connector 13.3.2. Chose the MIT license, and a separate public repository for the website.
- **Changed:** Added the `browser-demo` and `serve` commands, live metrics, a Grafana dashboard, `scripts/monitor.sh`, the website and the license (ADR-020). Updated the three reports.
- **Commands run:** `browserpool browser-demo` (E12), a watched run through the real API, Prometheus and Grafana, `make check`, `make test-deep`, `make smoke` and `pyright`.
- **Tests:** 339 passed, 0 failed, 0 skipped. All 48,000 random workloads and the smoke run passed. Coverage is 94% overall and 97% for the core parts. The first full check failed on one unused import and one type error in the website builder; both were fixed and the check was repeated.
- **Outcome:** Cold Chrome starts took 0.31 s on this laptop, against 2 s assumed in the simulator. The dashboard was seen working with a real simulated run. The website was checked at desktop and phone sizes, in light and dark.
- **Problems found:**
  - Grafana 13 no longer includes its Prometheus connector, so every panel first failed. It is now a separate setup step.
  - The website first coloured uncertain results as savings. Only results whose interval excludes zero are coloured now.
- **Not done:** Docker, paid cloud browsers and a demo recording. The website is built but not published.
- **Next:** Jai reviews the website and decides on publication.

## 2026-12-25: Phases 6 and 7 started
- **Goal:** Finish the project with a working demonstration and a results website.
- **Permission:** Jai asked for this entry to be pushed, and for phases 6 and 7 to start with only the recommended scope.
- **Planned at the time of this entry:**
  1. Measure cold and prewarmed starts of a real browser on this Mac, using only a test page owned by the project.
  2. A local API that runs approved simulations, with metrics.
  3. A monitoring dashboard.
  4. A static website where anyone can explore the results.
- **Left out:** Paid cloud browser sessions. Docker is left until last and is optional.
- **Research results:** Unchanged. The held-out data stays closed.

## 2026-12-24: Sensitivity check and three reports
- **Goal:** Find out whether the savings survive other prices, start-up times, session lengths and traffic, then explain the project to three kinds of reader.
- **Permission:** Jai asked for this work to be pushed to the private GitHub repository on Jai's behalf. This covers this push only.
- **Changed:** Added the `sensitivity` command, its plan and tests, and three Word reports with their figures and sources in [reports](reports/README.md). A small script writes the Word files and Chrome draws the figures. No new packages.
- **Commands run:** `browserpool sensitivity --workers 7` (exit 0, 3 hours 9 minutes), a separate recalculation, `make check`, `make test-deep`, `make smoke` and `pyright`.
- **Tests:** 306 passed, 0 failed, 0 skipped. All 48,000 deep random cases and the smoke run passed. Coverage is 97%. Pyright reports no problems.
- **Outcome:** Savings on batches and combined demand survived 9 and 10 of 11 changes. On random surges the policy was cheaper as tuned in all 11, but only 3 passed the stricter rule. On smooth demand, forecasting sometimes cost more (E08).
- **Problems found:**
  - The run took more than twice as long as first estimated, because the replays were not counted beforehand.
  - One of the four seeds has overlapping surges that nearly fill the pool, which makes the random-surge interval very wide.
- **Next:** Jai reviews the Phase 5 gate. Then Phase 6.

## 2026-12-24: Phase 5 final test run
- **Goal:** Open the held-out data once and report whatever it shows.
- **Approval:** Jai approved the plan before the data was opened. No code, setting or rule changed between the opening and the report.
- **Commands run:** `browserpool final-test --workers 8 --open-held-out` (exit 0, 97 minutes), then a separate recalculation from the saved rows. `make check` was repeated after the documents were updated.
- **Outcome:** The three primary scenarios were cheaper with forecasts. The 15% goal was met on random surges only. Seven of the other ten feasible scenarios were practically the same, and quiet nights were slightly dearer (E03 and E09).
- **Problems found:**
  - The first version of the separate check disagreed on one row (W08). The check was at fault, not the report.
  - The "cheaper" finding for W05 depends on how costs are interpolated, so it is reported with a warning.
- **Next:** Sensitivity to prices, boot times and traffic, on development data. Then the Phase 5 gate.

## 2026-12-24: Phase 5 final test prepared
- **Goal:** Fix every choice in writing and prove that the final test works, before reading any held-out data.
- **Changed:** Added the [final test plan](FINAL_TEST_PLAN.md), frozen settings, the unseen scenario W15, confidence intervals, the claim rules, and the `freeze-policies` and `final-test` commands. No new packages.
- **Commands run:** `browserpool final-test --workers 8` (rehearsal), `make check`, `make test-deep`, `make smoke` and `pyright`.
- **Tests:** 295 passed, 0 failed, 0 skipped. All 48,000 deep random cases passed. Coverage is 97%. Pyright reports no problems.
- **Outcome:** The rehearsal ran from start to finish. The held-out data has not been read.
- **Problems found and fixed:**
  - The timetable policy would have learned from data 17 days old at the time of the test, while models retrain daily (ADR-018).
  - The equal-service comparison had no answer on a seed where demand exceeded capacity (E03 rehearsal).
  - W15 was first saved beside the development scenarios, where a repeatability test replayed a piece of it. No result was looked at. It now has its own folder.
- **Next:** Jai approves or changes the plan. Then the held-out data is opened once.

## 2026-12-23: Phase 4 predictive policies
- **Goal:** Find out whether forecasts reduce cost at the same service level, with a safe fallback.
- **Changed:** Added policies P5 and P6, the `true_rate` reference, forecasts prepared once per replay with daily retraining, a drift guard, two fallbacks, equal-service and seed-by-seed reports, three stress scenarios and five experiment files. No new packages.
- **Commands run:** `make check`, `make test-deep`, `make smoke`, `pyright`, and the comparisons in E03 and E10.
- **Tests:** 270 passed, 0 failed, 0 skipped. All 48,000 deep random cases passed. Coverage is 97%. Pyright's three earlier warnings are fixed.
- **Outcome:** Forecasts cut the avoidable cost by 36% on random surges and by about 13% on scheduled batches and the combined scenario. They made little or no difference elsewhere.
- **Problems found and fixed:**
  - The first drift guard was too cautious and cost more than having none (ADR-015).
  - An infinite forecast raised a numeric warning instead of being rejected quietly.
  - Models missing from the settings file caused an error instead of using the defaults.
- **Next:** Jai reviews the Phase 4 gate. Then Phase 5 fixes the final plan and opens the held-out data once.

## 2026-12-21: First publication to GitHub
- **Goal:** Put the project and its documentation on GitHub.
- **Permission:** Jai asked an AI coding assistant to create the repository and push it on Jai's behalf. This covers this publication only; the publishing rule still applies to later ones.
- **Changed:** Expanded the README and added a [progress report](PROGRESS.md).
- **Checks:** Scanned for secrets, email addresses and local paths; none were found.
- **Still open:** Project license and wording about AI assistance.

## 2026-12-21: Phase 3 demand forecasting
- **Goal:** Find out whether learned models forecast demand better than simple ones, without leaking future information.
- **Changed:** Added 31 causal inputs, seven models, calibration, scores, the `forecast-study` command, a true-rate reference, a model card and a speed benchmark. Added `lightgbm` 4.7.0 and `scikit-learn` 1.9.1 with five packages they need.
- **Commands run:** `make format`, `make check`, `make test-deep`, `make smoke`, `pyright src tests scripts`, `python scripts/benchmark_forecast.py` and the full forecast study twice (E02).
- **Tests:** 231 passed, 0 failed, 0 skipped. All 48,000 deep random cases passed. Coverage is 97%.
- **Outcome:** Learned models help on demand with sharp structure and add almost nothing on smooth demand. They fail after a lasting change if they are not retrained.
- **Problems found and fixed:**
  - Models crashed for a customer with no demand at all, or with less than a week of history.
  - The regression model did not converge with zero penalty. The setting was replaced and the study repeated.
  - Training times were stored with the scores, so repeated runs could not match. They are now kept separately.
- **Still open:** Pyright, used only in the editor, reports three type mismatches around LightGBM and other library calls. The mypy gate passes. They were left so that the code still matches the recorded study.
- **Next:** Jai reviews the Phase 3 gate; then Phase 4 connects forecasts to scaling decisions.

## 2026-12-21: Phase 2 conventional policies and command line
- **Goal:** Conventional policies strong enough to be a fair test for the predictive ones, and runs that anyone can repeat.
- **Changed:** Added policies P1 to P4, frozen data splits, flawed-telemetry handling, run records, a tuning and comparison runner, and the `generate`, `validate-trace`, `simulate` and `compare` commands. Added `typer` 0.29.3 and five packages it needs. Pyright now uses the project environment.
- **Commands run:** `make format`, `make check`, `make test-deep`, `make smoke`, `pyright src tests`, and the development comparison (E03).
- **Tests:** 176 passed, 0 failed, 0 skipped. All 48,000 deep random cases passed. Coverage is 98%.
- **Problems found and fixed:**
  - The first tuning ranges were too narrow, which made the baselines look more expensive than they are. The ranges were widened and the comparison repeated (ADR-010).
  - The first full check failed because the import rules did not cover the new command-line module. It now has its own rule.
  - Two figures in the first draft of the notes were wrong. They were recalculated from the saved results and corrected.
- **Repeatability:** The final comparison ran twice, before and after a formatting-only code change. All 1,498 rows matched except their run IDs, which include the code version.
- **Next:** Jai reviews the Phase 2 gate; then Phase 3 adds forecasting. Jai accepted ADR-009 the same day.

## 2026-12-21: Phase 1 traces and simulator
- **Goal:** A simulator whose answers can be trusted before any policy or model depends on it.
- **Changed:** Added 14 scenarios, trace generation and storage, the event engine, cost ledger, service metrics, a state auditor and a benchmark.
- **Commands run:** `make format`, `make check`, `make test-deep`, `make benchmark`.
- **Tests:** 134 passed, 0 failed, 0 skipped. All 48,000 deep random cases passed.
- **Bugs found and fixed:**
  - The launch budget was renewed at time zero, doubling the first interval's allowance.
  - Requests cut off at the end of a run were still counted as queued.
  - A freed emergency slot waited for the next control tick.
  - After a host failure, an interrupted request ignored idle browsers on other hosts. The usual 400 random cases missed this; two of three 8,000-case searches found it. The deep search is now part of the phase gate.
- **Correction:** One failing test was wrong rather than the engine: its expected time had an arithmetic error.
- **Design change:** Service targets now use a denominator that no policy can influence (ADR-007).
- **Next:** Jai reviews the Phase 1 gate; then Phase 2 adds the baseline policies and command line.

## 2026-12-21: Phase 0 package and quality gates
- **Goal:** A locked environment and quality checks that are known to catch faults.
- **Decisions:** Jai accepted ADR-001 to ADR-005 and asked for engineering judgement over strict adherence to the plan, with validation as the priority (ADR-006).
- **Changed:** Added the package skeleton, lockfile, Makefile, `.gitignore`, README and three tests. Default tests block Python network connections and name lookups. Installed Pyright 1.1.414 globally through npm.
- **Commands run:** `uv lock`, `make setup`, `make format`, `make check`, `pyright src tests`.
- **Tests:** 3 passed, 0 failed, 0 skipped. Format, lint, mypy and Pyright are clean. The 100% coverage covers only two statements, so it says nothing yet about project quality.
- **Gate check:** A fresh copy set up from the local package cache and passed. Planted format, lint, type, coverage and test faults each made their gate fail.
- **Problems found:** The first date cutoff excluded the approved Hypothesis release by a day and was corrected. Ruff was also scanning Markdown; the preserved spec was unchanged, and Markdown is now excluded.
- **Next:** Jai reviews the Phase 0 gate; then Phase 1 begins with schemas and traces.

## 2026-12-21: Phase 0 setup
- **Goal:** Agree the working rules, skills and dependencies before writing code.
- **Changed:** Preserved the spec; wrote rules and ten task guides for AI coding tools, the Phase 0–1 plan and five proposed decisions. Files were drafted by an AI coding assistant for Jai's review.
- **Checks run:** Machine and tool inspection; word-level comparison of the two source documents; dependency resolution without installation; review of plugin and skill source text; short calculations of boot-time and stock-out probabilities.
- **Tests:** None. There is no project code yet.
- **Problems found:** The spec's quantile grid may be too low for its SLO at low traffic; the full experiment is about 1.28 billion simulated requests; Docker is missing.
- **Next:** Jai reviews the skills and decisions and approves the Phase 1 packages.
