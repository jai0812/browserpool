# BrowserPool

**Can demand forecasts keep enough cloud browsers ready while wasting less money than ordinary autoscaling?**

BrowserPool is a machine learning infrastructure project that tests this in simulation. It includes a demand generator, a browser-pool simulator, conventional and predictive scaling policies, forecasting models, and a reproducible way to compare them.

> **Status (25 December 2026):** the research, local API, dashboard and website are built. Results are simulated, except the browser start-up times in section 5.

**Website:** [browserpool.sharmajai.com](https://browserpool.sharmajai.com) shows the autoscaler at work, the results and all documentation.

Built by Jai Sharma with AI coding assistance (Claude Code). Jai set the direction and approved the plan, tools and final test.

This is an independent project. It is not affiliated with or endorsed by any browser provider, and all prices and demand are assumptions.

**Reports (Word):** [Simple guide](docs/reports/1-simple-guide.docx), for everyone · [Technical report](docs/reports/2-technical-report.docx), for engineers · [Complete documentation](docs/reports/3-complete-documentation.docx), with every log and table

**Contents:** [The problem](#the-problem) · [Results so far](#results-so-far) · [How it works](#how-it-works) · [Quick start](#quick-start) · [Commands](#commands) · [Watch a run](#watch-a-run) · [How experiments are kept honest](#how-experiments-are-kept-honest) · [Testing](#testing) · [Project layout](#project-layout) · [Limitations](#limitations) · [Roadmap](#roadmap) · [Documentation](#documentation)

## The problem
Automated tools often need a real web browser running in the cloud. Each session gets its own fresh browser, which is destroyed afterwards so that no data leaks between customers.

Starting a browser takes time. In this project's assumptions a typical start takes 2 seconds, and one in twenty takes 8 seconds or more. That leaves two bad options:

- **Keep too few browsers ready,** and customers wait.
- **Keep too many ready,** and you pay for idle machines.

An autoscaler decides, every few seconds, how many spare browsers to keep. Conventional ones react to recent demand. A predictive one would try to prepare before demand arrives.

**Service target used here:** 99% of requests ready within 1 second, and 99.5% within their deadline (10 seconds).

## Results so far
All numbers are **simulated**, except in section 5. Section 3 comes from the final test, and the others from development data.

### 1. Conventional policies are hard to beat
Five policies were compared on 14 demand scenarios. Each of the four adjustable ones had 24 settings to try. The best settings were chosen on one random seed and replayed on two others.

| Scenario | Cheapest policy that met the target | Cost | Extra cost over keeping no spares |
|---|---|---|---|
| Constant demand | Fixed pool | $369.13 | $41.84 |
| Daily and weekly cycles | Timetable | $357.37 | $38.20 |
| Scheduled batch jobs | Timetable | $200.82 | $36.22 |
| Random surges | Reactive | $423.38 | $78.30 |
| Lasting jump in demand | Target tracking | $480.08 | $51.44 |
| Clustered bursts | Target tracking | $409.12 | $91.92 |
| Long sessions | Timetable | $279.48 | $33.51 |
| Two browser sizes | Target tracking | $567.08 | $133.77 |
| Sessions become longer | Timetable | $268.42 | $33.12 |
| Quiet nights | Timetable | $319.03 | $32.51 |
| Slow, failing starts* | Timetable | $367.24 | $40.15 |
| Demand above capacity | None met it | – | – |
| Delayed, missing metrics* | Timetable | $367.40 | $39.88 |
| Several effects combined | Target tracking | $374.95 | $59.24 |

Costs cover two seeds of four simulated days each. Small differences may not be real.
*The incidents and metric gaps in these scenarios fall outside the days compared.

- **Keeping no spares is not an option:** only 4% to 13% of requests were then ready within 1 second.
- **Most of the bill is unavoidable.** It pays for the sessions themselves. Only the last column can be reduced by better scaling, so savings will be measured against it, with total cost always shown too.

[Full table](docs/results/baselines-development.md)

### 2. Forecasting helps only on some kinds of demand
Seven models, from a constant to LightGBM, predicted demand 30 seconds ahead. The table shows how much error the main LightGBM model removed compared with a moving average. "Best possible" means knowing the hidden true arrival rate.

| Demand | LightGBM | Best possible |
|---|---|---|
| Random surges | 18.9% | 30.6% |
| Clustered bursts | 14.2% | 53.8% |
| Several effects combined | 9.5% | 41.3% |
| Scheduled batch jobs | 5.4% | 5.9% |
| Quiet nights | 4.0% | 4.2% |
| Lasting jump in demand | 19.7% **worse** | 1.2% |
| The other nine demand series | 0.0% to 1.6% | 0.0% to 1.9% |

- **On smooth demand there is almost nothing left to predict.** The remaining error is chance.
- **LightGBM was selected for 5 of 15 demand series.** Simpler methods won the rest under a rule fixed before any scores were seen.
- **Learned models failed when demand jumped and stayed high,** because they had not been retrained.
- **The uncertainty estimates are close to honest.** For the selected models, the 95% forecast covered 94% to 95.5% of outcomes.

[Full report](docs/results/forecasts-development.md) · [Model card](docs/MODEL_CARD.md)

### 3. Acting on forecasts saves money, but only on some demand
This is the project's main question, answered by a final test that was run once. The [plan](docs/FINAL_TEST_PLAN.md) fixed the policies, settings, savings goal and rules for claims before the data was opened. The test used ten new random seeds and later days, plus a demand pattern on which no policy had been compared (five seeds).

Each row compares one predictive with one conventional policy, both picked beforehand. "Avoidable cost" is the cost above keeping no spares. "At equal service" compares both where the same share of requests is ready within 1 second.

| Demand | Avoidable cost, as tuned | At equal service | Total cost | Ready within 1 s (conventional → predictive) | Finding |
|---|---|---|---|---|---|
| Random surges | **-36.6%** (-36.8 to -36.5) | **-37.9%** (-41.4 to -34.4) | -6.3% | 98.54% → 98.59% | Cheaper, 15% goal met |
| Several effects combined | **-13.8%** (-14.5 to -13.2) | **-10.5%** (-11.4 to -9.6) | -2.3% | 99.10% → 98.97% | Cheaper, goal missed |
| Scheduled batch jobs | **-10.1%** (-10.6 to -9.6) | **-9.4%** (-9.9 to -8.8) | -1.8% | 99.30% → 99.28% | Cheaper, goal missed |
| New pattern (exploratory) | -35.9% (-36.4 to -35.5) | -18.4% (-19.0 to -17.8) | -7.7% | 99.54% → 99.87% | Cheaper, goal met |

![Change in avoidable cost for every scenario in the final test](docs/reports/figures/final_changes.png)

Brackets hold confidence intervals: 98.3% for the first three rows, which were the claims under test, and 95% for the last.

- **The savings held on data nothing had seen,** and appeared on every seed. The 15% goal was met on one of the three main scenarios.
- **Neither policy met the 99% target on random surges.** On some seeds, surges overlapped and demand exceeded the pool's limit.
- **On most other demand, forecasting is not worth the trouble.** Seven of the ten other feasible scenarios were practically the same. On quiet nights the forecast cost slightly more.
- **Averaged over all 13 feasible scenarios,** the avoidable cost fell by 4.8%.
- **A drift guard matters.** In an earlier stress test, a model that could not follow a jump in demand would have had only 86.4% of requests ready within 1 second. The guard kept it at 99.6%.

[Full final report](docs/results/final-test.md) · [Notes and limits](docs/EXPERIMENTS.md) · [Earlier validation](docs/results/predictive-validation.md) · [Stress tests](docs/results/predictive-stress.md)

**What it looks like.** During one surge, target tracking (blue) reacts late and then holds too many spares. The forecast (orange) lets the pool shrink sooner.

![One surge handled by two policies](docs/reports/figures/surge.png)

### 4. Do the savings survive other assumptions?
One assumption was changed at a time, and every policy was tuned again. This used development data. A saving survives if it holds both as tuned and at equal service.

| Demand | Survives (of 11 changes) | Avoidable cost as tuned, across changes |
|---|---|---|
| Several effects combined | **10** | -8.0% to -30.2% |
| Scheduled batch jobs | **9** | 0.0% to -21.7% |
| Random surges | **3** | -8.0% to -55.8% |
| Daily and weekly cycles | No saving to begin with | -2.6% to +4.7% |

![How the savings change with the assumptions](docs/reports/figures/sensitivity.png)

- **Prices hardly change the percentages.** Start-up times and traffic matter more.
- **Random surges are less certain than the final test suggests.** Forecasting was cheaper as tuned in all 11 changes, but at equal service the four seeds disagreed too much in most of them. One seed had surges that nearly filled the pool.
- **On smooth demand, forecasting can cost more,** with slower starts or four times the traffic.
- **Settings do not transfer.** With old settings and a quarter of the traffic, predictive policies served only 95.8% to 97.8% within 1 second.

[Full table](docs/results/sensitivity.md)

### 5. How fast does a real browser start?
Measured on one laptop (Apple M5, Chrome 159), 40 starts of each kind with a small local test page:

| Start | Median wait | Ready within 1 s |
|---|---|---|
| Cold | 0.31 s | 40 of 40 |
| Prewarmed | 0.04 s | 40 of 40 |

This is much faster than the 2 seconds assumed in the simulator, which allows for a cloud service that also has to start a machine or container. **Measure your own start-up time first:** if cold starts are this fast, a warm pool may not be worth its cost. This says nothing about any provider. [Full measurement](docs/results/browser-starts.md)

### What is not known yet
Whether any of this holds on real traffic, or when several assumptions change at once.

## How it works
```mermaid
flowchart LR
    S[Scenario file<br/>and random seed] --> T[Demand trace]
    T --> E[Simulator]
    T --> F[Forecast models]
    F --> P[Scaling policy]
    P -- "launch or retire" --> E
    E -- "pool state, recent demand" --> P
    E --> M[Service, cost<br/>and run records]
```

**Demand.** 14 scenario files describe patterns such as daily cycles, surges and batch jobs. The same file and seed always give the same requests. A 15th scenario is kept apart, to test the finished system on something new.

**Simulator.** It processes events in exact time order, using whole microseconds. It models start-up times, failures, host capacity, queues, deadlines, cancellations and host outages.

```mermaid
stateDiagram-v2
    [*] --> Provisioning: launch
    Provisioning --> Ready: started
    Provisioning --> Failed: start failed
    Ready --> Busy: given to one request
    Ready --> Terminating: not needed
    Busy --> Terminating: session ends
    Terminating --> Terminated: cleaned up
    Failed --> [*]
    Terminated --> [*]
```

A browser never goes from Busy back to Ready.

**Policies.** Every 15 seconds a policy chooses how many spare browsers to hold.

| Policy | Rule |
|---|---|
| Cold start | Keep none; the reference point |
| Fixed | Always keep the same number |
| Reactive | Grow when requests wait or spares run low; shrink after a calm period |
| Target tracking | Cover recent average demand, plus a safety reserve |
| Scheduled | Follow a weekday and weekend timetable learned from past days |
| Predictive | Cover forecast demand, plus a safety reserve or at a chosen level of caution |

A predictive policy hands over to target tracking when its forecast is missing, invalid, out of date or doing worse than a moving average.

**Forecasts.** Models predict arrivals 15, 30, 60 and 120 seconds ahead at five levels of caution, from the median to a near-worst case.

**Cost.** Every second of every browser's life is charged: $0.04 per hour plus $0.001 per launch for a standard browser. These prices are assumptions.

More detail: [architecture](docs/ARCHITECTURE.md) and [data card](docs/DATA_CARD.md).

## Quick start
You need [uv](https://docs.astral.sh/uv/) and Make. The project was developed on macOS with Apple Silicon and Python 3.12, and has not been tested on other systems. On a Mac, LightGBM also needs `libomp` (`brew install libomp`).

Get the code by cloning this repository, or [download it as a ZIP](https://github.com/jai0812/browserpool/archive/refs/heads/main.zip) and unpack it. No GitHub account is needed.

From the project folder, install the exact locked packages:

```bash
make setup
```

Run the whole pipeline on tiny inputs:

```bash
make smoke
```

Replay one simulated day with eight spare browsers:

```bash
uv run browserpool simulate --scenario configs/scenarios/w02-seasonal.yaml --policy '{"kind": "fixed", "target": 8}'
```

This prints the share of requests served in time and the total cost, and saves the run under `artifacts/runs/`. After setup, everything runs offline. No accounts or API keys are needed.

## Commands
| Command | What it does |
|---|---|
| `uv run browserpool generate` | Create a demand trace |
| `uv run browserpool validate-trace` | Check a saved trace |
| `uv run browserpool simulate` | Replay one policy |
| `uv run browserpool compare` | Tune and compare policies |
| `uv run browserpool forecast-study` | Tune and compare forecast models |
| `uv run browserpool sensitivity` | Repeat the comparison under other assumptions |
| `uv run browserpool browser-demo` | Time real Chrome starts on your computer (needs Google Chrome) |
| `uv run browserpool serve` | Start the local API |
| `make website` | Build the website into `website/public/`. Run it after any document changes |
| `make check` | Format, lint, type and test checks |
| `make test-deep` | Search 48,000 random workloads for broken rules |
| `make benchmark` | Measure simulator speed |
| `make reports` | Redraw the figures and rebuild the Word reports (needs Google Chrome on a Mac) |

Add `--help` to any `browserpool` command for its options.

**Policy settings for `simulate`:**

```text
{"kind": "cold"}
{"kind": "fixed", "target": 8}
{"kind": "reactive", "low_ready": 0.25, "grow": 1.5, "calm_s": 300}
{"kind": "target_tracking", "half_life_s": 300, "safety": 2, "buffer": 1}
{"kind": "scheduled", "quantile": 0.95, "scale": 0.6}
{"kind": "predictive_point", "model": "tree_poisson", "safety": 1}
{"kind": "predictive_quantile", "model": "tree_poisson", "level": 0.89}
```

**Repeat the published results.** On a 10-core Apple M5 these took about 3, 9 and 47 minutes. The last one also stores forecasts under `artifacts/tapes/`; you can delete that folder at any time.

```bash
uv run browserpool compare --config configs/experiments/baselines-development.yaml
```

```bash
uv run browserpool forecast-study --config configs/experiments/forecasts-development.yaml
```

```bash
uv run browserpool compare --config configs/experiments/predictive-validation.yaml --workers 8
```

The sensitivity check took 3 hours 9 minutes:

```bash
uv run browserpool sensitivity --workers 7
```

## Watch a run
The local API and dashboard need Prometheus and Grafana (`brew install prometheus grafana`). Set up Grafana's Prometheus connector once:

```bash
make monitor-setup
```

Start everything. Press Ctrl-C to stop it again:

```bash
make monitor
```

Open `http://127.0.0.1:3000/d/browserpool`. In a second terminal, start one simulated day that plays in three minutes:

```bash
curl -H 'Content-Type: application/json' -d '{"scenario": "w04-random-pulses", "policy": {"kind": "predictive_point", "model": "tree_poisson", "safety": 1}, "hours": 24, "pace": 480}' http://127.0.0.1:8000/v1/runs
```

The first run trains its forecast model before anything moves.

![The dashboard during a simulated run](docs/images/dashboard.png)

| API address | What it does |
|---|---|
| `POST /v1/runs` | Start a simulation |
| `GET /v1/runs/{id}` | Check its progress |
| `DELETE /v1/runs/{id}` | Cancel it |
| `GET /v1/runs/{id}/summary` | Read its results |
| `GET /v1/scenarios` | List the scenarios |
| `GET /metrics` | Metrics for Prometheus |

Only your own computer can reach these programs. Prometheus and Grafana setup files are in `monitoring/`.

## How experiments are kept honest
- **Same demand for everyone.** Every policy faces identical requests and limits. A comparison stops if they differ.
- **Failures count.** Rejected and timed-out requests count against the service target. A slow policy cannot look better because customers gave up.
- **No view of the future.** Tests replace all future data with random values and require every forecast input to stay the same.
- **Separate data.** Days 0–28 train, 28–38 tune, 38–45 calibrate and select, and 45–56 are the final test. The final test data was opened once, for a plan written beforehand. The code refuses to open it for any other plan.
- **Equal effort.** Each adjustable policy gets the same number of settings to try.
- **Repeatable runs.** Records include the full configuration and checksums of the demand and code.
- **Bad results stay in.** Missed targets, failed approaches and corrections are kept in the [experiment log](docs/EXPERIMENTS.md).

## Testing
On 25 December 2026, all **341 tests passed**, with none skipped. Coverage is 94% overall and 97% for the simulator, policies, forecasting and evaluation. The simulator is also checked against answers it did not produce:

- With a fixed start-up time, every request's ready time matches a textbook formula to the microsecond.
- Waiting times agree with the Erlang C queueing formula within sampling error.
- In 48,000 random workloads, every rule is checked after every event.
- Bugs planted on purpose, such as reusing a browser, are caught.

The random search found a real bug that ordinary tests had missed: after a host failed, an interrupted request kept waiting while a browser sat idle elsewhere. See the [test plan](docs/TEST_PLAN.md).

**Speed:** the simulator replays about 150,000 to 190,000 requests per second on one core of an Apple M5.

## Project layout
```text
configs/scenarios/       Demand patterns
configs/stress/          Incidents, lost metrics and falling demand
configs/experiments/     Experiment definitions
configs/splits.yaml      Which days and seeds may be used for what
src/browserpool/
  traces/                Generate, check and store demand
  simulator/             Event engine, cost ledger and rule checker
  controller/            Scaling policies
  forecasting/           Inputs, models, calibration and scores
  evaluation/            Metrics, comparisons and run records
  api/                   Local API and live metrics
  adapters/              Real-browser measurement
  cli.py                 Command line
monitoring/              Prometheus and Grafana setup
website/                 Website source
tests/                   Unit, random-workload and integration tests
scripts/                 Speed benchmarks, report and website builders
docs/                    Design, decisions, experiments and results
docs/reports/            Three Word reports, their sources and figures
```

## Limitations
- **Nearly everything is simulated.** Only the browser start-up times were measured, on one laptop. Success here would not prove success on real traffic.
- **Demand and prices are invented.** They do not describe any real provider.
- **One simulated world.** The final test used ten new random seeds, but the same demand generator, prices and start-up times as development.
- **Customers never retry** after a failed request, and their behaviour does not affect one another.
- **Narrow intervals are not certainty.** They cover chance differences between seeds, not wrong assumptions about demand or prices.

## Roadmap
| Phase | Goal | Status |
|---|---|---|
| 0 | Environment and quality checks | Done |
| 1 | Demand generator and simulator | Done |
| 2 | Conventional policies and command line | Done |
| 3 | Demand forecasting | Done |
| 4 | Policies that use forecasts, with a safe fallback | Done |
| 5 | Final test on unseen data, with confidence intervals | Done |
| 6 | Local API, monitoring and a real-browser demo | Done, without Docker |
| 7 | Research report and public website | Done |

## Documentation
| Document | Read it for |
|---|---|
| [Progress report](docs/PROGRESS.md) | What has been built and learned, in plain language |
| [Architecture](docs/ARCHITECTURE.md) | How the parts fit together |
| [Experiments](docs/EXPERIMENTS.md) | Every run used as evidence, with its limits |
| [Decisions](docs/DECISIONS.md) | Design choices and the alternatives |
| [Production readiness](docs/PRODUCTION_READINESS.md) | What a real deployment would still need |
| [Data card](docs/DATA_CARD.md) | How demand is generated |
| [Model card](docs/MODEL_CARD.md) | What the forecasts can and cannot do |
| [Test plan](docs/TEST_PLAN.md) | What is tested and what is not |
| [Development log](docs/DEVELOPMENT_LOG.md) | Work done, including mistakes |

## License
[MIT](LICENSE)
