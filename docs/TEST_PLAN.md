# Test plan

Results are from 2026-12-25 on an Apple M5 with 10 cores and 16 GB memory, using Python 3.12.16.

| Command | Contents | Latest result |
|---|---|---|
| `make check` | Format, lint, types, all tests and coverage | 341 passed, 0 failed, 0 skipped; branch-aware coverage 94% overall and 97% for the simulator, policies, forecasting and evaluation |
| `make test-deep` | 48,000 random workloads, with every rule checked after every event | 6 of 6 runs passed |

Test names start with the spec's test ID.

| IDs | Topic | File | Status |
|---|---|---|---|
| T01–T08 | Traces and schema | `tests/unit/test_traces.py` | Pass |
| T09–T18 | Lifecycle | `tests/unit/test_lifecycle.py` | Pass |
| T19–T28 | Queue and deadlines | `tests/unit/test_queueing.py` | Pass |
| T29–T37 | Capacity | `tests/unit/test_capacity.py` | Pass |
| T38–T46 | Accounting | `tests/unit/test_accounting.py` | Pass |
| T78, T79 | Random streams | `tests/integration/test_reproducibility.py` | Pass |
| T64–T72 | Conventional policies | `tests/unit/test_policies.py` | Pass |
| T76, T77, T81 | Repeatable runs, equal demand, replay from saved traces | `tests/integration/test_runs.py`, `test_reproducibility.py` | Pass |
| T82–T84, T86, T88–T90 | Pipeline, clear errors, output schema, help, failures | `tests/integration/test_runs.py` | Pass, without model training |
| T47–T63 | Inputs, leakage, models, saving, calibration, data separation | `tests/unit/test_forecasting.py`, `tests/integration/test_forecast_study.py` | Pass |
| T73–T75 | Model fallback and drift guard | `tests/unit/test_predictive.py`, `tests/integration/test_forecast_tapes.py` | Pass |
| Phase 5 | Intervals, claims, frozen settings, single opening of held-out data | `tests/unit/test_intervals.py`, `tests/integration/test_final.py` | Pass |
| Phase 5 | Changed assumptions, other prices, retuning, development data only | `tests/integration/test_sensitivity.py` | Pass |
| T91–T98 | API: health, typed requests, refusals, repeat keys, results, metrics, few labels | `tests/integration/test_api.py` | Pass |
| T109–T114 | Browser demo with a pretend browser: own process and profile, clean-up, one at a time | `tests/unit/test_browser_demo.py` | Pass; real Chrome was run once by hand (E12) |
| T115–T120 in part | No outside addresses, local listening only, no passwords, known files only | `tests/integration/test_api.py`, `tests/unit/test_monitoring.py` | Pass |
| T80, T85, T87, T99–T108, T121, T122 | Remaining units, stress and packaging tests | Not written as named tests | No container was built |

## Evidence beyond the required cases
| Check | Independent source | Tolerance |
|---|---|---|
| Ready time of every request with a fixed boot time | Textbook recursion for first-come service | Exact, to the microsecond |
| Waiting probability and mean wait | Erlang C formula | 4 standard errors over 12 runs, each error under 5% |
| Browser-seconds in each state | Sum over request data | Exact |
| Planted bugs: browser reuse, double assignment, early release, lost order, wrong deadline rule, missing charge | The checks themselves | Each must be detected |

## Not covered
- The exact recursion needs fixed boot times, so random boot times are checked by invariants and hand-worked cases only.
- Theory checks use one browser profile and no cancellations, deadlines or failures.
