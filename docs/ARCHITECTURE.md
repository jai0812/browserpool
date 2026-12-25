# Architecture

Implemented so far: demand traces, the event engine, cost accounting, conventional and predictive policies, fair comparisons, demand forecasting, the command line, a local API with live metrics, and a real-browser measurement.

```mermaid
flowchart LR
    S["Scenario file"] --> G["Trace generator"]
    G --> T["Immutable trace"]
    T --> E["Event engine"]
    E -->|"what an operator could see"| P["Policy"]
    P -->|"launch / retire requests"| E
    E --> L["Outcomes and cost ledger"]
    L --> M["Metrics"]
```

| Part | Code | Role |
|---|---|---|
| Configuration | `config.py` | Validated scenarios. Unknown fields are rejected. |
| Contracts | `schemas.py` | `Trace`, `Observation`, `Decision`, `Policy` |
| Randomness | `randomness.py` | One independent stream per purpose |
| Traces | `traces/` | Generate, validate, store, and bin as an observer sees them |
| Engine | `simulator/engine.py` | Owns all state; applies every limit |
| Ledger | `simulator/ledger.py` | Exact time in each state |
| Auditor | `simulator/audit.py` | Recomputes engine state after every event, in tests |
| Metrics | `evaluation/metrics.py` | Service levels, latency and cost |
| Policies | `controller/` | Choose a target; share one planner for launches and retirements |
| Runs | `evaluation/runs.py` | Replay one policy and save a reproducible record |
| Comparison | `evaluation/compare.py` | Tune, select and evaluate, with held-out data locked |
| Forecasting | `forecasting/` | Causal inputs, models, calibration and scores |
| Forecast study | `evaluation/forecast_study.py` | Tune, calibrate and judge models on separate data |
| Forecasts for replays | `evaluation/tapes.py` | Trains models day by day and stores what a policy may see at each decision |
| Summaries | `evaluation/summary.py` | Compare policies at equal service and seed by seed |
| Final test | `evaluation/final.py`, `evaluation/intervals.py` | Freeze settings, replay them once on held-out data, and judge claims with confidence intervals |
| Sensitivity | `evaluation/sensitivity.py` | Repeat the comparison under other start-up times, session lengths, traffic and prices |
| Local API | `api/` | Queue and run approved simulations, and export live metrics |
| Real browsers | `adapters/` | Time real Chrome starts with a local test page |
| Command line | `cli.py` | `generate`, `validate-trace`, `simulate`, `compare`, `forecast-study`, `freeze-policies`, `final-test`, `sensitivity`, `browser-demo`, `serve` |

A test enforces which parts may import which. The engine does not know which policies or models exist.

## Browser lifecycle
```mermaid
stateDiagram-v2
    [*] --> PROVISIONING
    PROVISIONING --> READY: boot succeeds
    PROVISIONING --> TERMINATED: boot fails or host stops
    READY --> BUSY: assigned to one request
    READY --> TERMINATING: idle limit, scale-down, host stops or drain
    BUSY --> TERMINATING: session ends for any reason
    TERMINATING --> TERMINATED: cleanup done
```

A browser occupies its host from launch until cleanup ends. BUSY never returns to READY.

## Order of simultaneous events
1. Session ends, cleanup, host changes
2. Cancellations, then deadlines
3. Boots and connections
4. Arrivals
5. Idle expiry and retries
6. Control decisions
7. End of horizon

So a connection that completes exactly at its deadline is late, while "within 1 second" includes exactly 1 second. An event may trigger another at the same instant, which then follows the same order.

## Shared rules for every policy
- **Emergency boots:** if more requests wait than browsers are booting, the engine starts boots within the limits. A policy cannot switch this off.
- **Launch budget:** emergency boots and policy requests share one budget, renewed at each control tick. Emergency boots go first.
- **Repeated failures:** after three failed boots in a row, launches of that profile pause for 1 s, doubling to at most 30 s.
- **Competing profiles:** the profile with the longest-waiting request goes first. If it does not fit, others may proceed, so large browsers can wait longer.
- **Host failure:** active sessions fail. A request that was still connecting returns to the front of its queue with its original deadline.
- **After the horizon:** arrivals and policy decisions stop, idle browsers shut down and existing work finishes. Anything left when the drain period ends is marked censored.

## Conventional policies
| Policy | How it chooses the number of spare browsers |
|---|---|
| Cold start (P0) | None |
| Fixed (P1) | A constant |
| Reactive (P2) | Grows when requests wait or spares run low; shrinks by a fifth after a calm period |
| Target tracking (P3) | Recent average demand over the lead time, plus a reserve proportional to its square root |
| Scheduled (P4) | A weekday and weekend timetable learned from training days |

**Lead time** is a slow boot (the 95th percentile of recent boots) plus the control interval and connection margin.

All of them use the same planner. It counts ready browsers and boots that should finish in time, launches any shortfall at once, and retires only what stayed unused for a full cooldown.

## Predictive policies
| Policy | How it chooses the number of spare browsers |
|---|---|
| Predictive point (P5) | Forecast demand over the lead time, plus the same kind of reserve as target tracking |
| Predictive quantile (P6) | A high quantile of forecast demand |
| True rate (P9) | Like P5, but given the hidden true arrival rate. A reference that cannot be deployed |

Demand does not depend on the policy, so forecasts are prepared once and read during the replay.

```mermaid
flowchart TD
    A[Decision] --> B{Forecast present?}
    B -- no --> C[Target tracking, extra reserve]
    B -- yes --> D{Worse than a moving average lately?}
    D -- yes --> E[Target tracking, same reserve]
    D -- no --> F{Counts up to date?}
    F -- "missing over 2 minutes" --> C
    F -- "yes, or missing briefly" --> G{Forecast valid?}
    G -- no --> C
    G -- yes --> H[Use the forecast]
```

Every run records how often each path was taken.

## How a comparison stays fair
- Every policy replays the same requests under the same limits. The run fails if demand differs.
- Each tuned policy has the same number of settings to try.
- The cheapest setting that meets both service targets is chosen on one seed and judged on others.
- Seeds are pooled by adding counts, never by averaging percentages.
- Test seeds and days are refused until the final evaluation.

Run records hold checksums of the demand and source code, the full configuration and package versions. Repeating a run gives identical files. Timings are stored separately because they vary.

Telemetry faults affect only demand counts. Policies always see the pool's true state, because the scheduler owns it.

## Forecasting
A forecast is made at each 15-second decision point. Its inputs use only counts that had already been published; its target is the arrivals that follow. Models are described in the [model card](MODEL_CARD.md).

**How leaks are prevented**
- Tests replace all future data with random values and require every input to stay exactly the same. They also confirm that a one-bin shift would be caught.
- Training targets that come within 3 minutes of a boundary between data splits are dropped.
- Traces are cut before the test days, so the study cannot read them.
- When demand is shuffled, learned models lose their advantage.

`true_rate` is a reference that knows the hidden arrival rate. It shows how much error is unavoidable and is never available to a policy.

## Local service
```mermaid
flowchart LR
    C["Client on this computer"] -->|"approved options"| A["API"]
    A --> Q["Queue of 4"] --> W["One worker"]
    W --> R["Replay"]
    R -->|"read only"| X["Live metrics"]
    X --> P["Prometheus"] --> G["Grafana dashboard"]
    R --> F["Saved results"] --> A
```

- It listens on `127.0.0.1` only and refuses requests addressed to any other name, so a website open in a browser cannot use it.
- It accepts scenario names from a list, never paths, addresses or commands. Held-out data is refused.
- Watching a run changes nothing: a test compares watched and unwatched results, and compares the metrics with the saved totals.
- Metric labels come from short fixed lists. All metrics describe simulated time and assumed prices, and add up over runs until the service stops.
