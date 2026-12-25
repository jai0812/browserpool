# Production readiness

**Status:** a plan. None of the steps below has been carried out. BrowserPool has only run in simulation, plus one measurement of real browser starts on a laptop.

This page answers the question an engineering team would ask next: what would it take to run this for real, and what would make us stop?

## Is it worth trying?
Check these in order. A "no" ends the exercise cheaply.

| Question | Why it decides | Evidence here |
|---|---|---|
| Are cold starts slower than your target? | If a cold start already meets it, no spares are needed | On one laptop, cold Chrome starts took 0.31 s, and all 40 met the 1-second target ([E12](EXPERIMENTS.md)) |
| Is idle capacity a real part of the bill? | Only that part can shrink. Sessions must be paid for anyway | A 36.6% cut in avoidable cost was 6.3% of the whole bill on random surges |
| Does demand surge, or follow set times? | Smooth demand leaves nothing for a forecast to add | Seven of 13 feasible scenarios in the final test were practically the same |
| Is a simple autoscaler already well tuned? | Tuning is cheaper than machine learning | Wider tuning changed the cheapest conventional policy in 8 of 13 scenarios |

## What exists and what is missing
| Need | Today | Still to build |
|---|---|---|
| Decision logic | Tested, with limits, a fallback and a drift guard | An adapter to a real orchestrator |
| Demand input | Simulated counts, with tests for late and missing data | A real metrics feed |
| Forecasts | Retrained daily; prepared before a replay | A live prediction service and a model store |
| Speed | One prediction takes 0.11 ms or less at the 95th percentile on an Apple M5 | A measurement of the whole decision path |
| Monitoring | Local Prometheus metrics and a Grafana dashboard | Alerts and an on-call guide |
| Isolation | One session per browser, checked after every simulated event | Enforcement by the real platform |
| Access control | The API listens on the local computer only | Sign-in, permissions and an audit trail |
| Packaging | A locked Python environment | A container and automatic builds |

## How to introduce it
Each step has a way back. The current autoscaler stays in place throughout.

1. **Record.** Collect arrivals, start-up times and session lengths for at least four weeks. Replay them in the simulator and tune every policy again. Settings from this project do not transfer.
2. **Shadow.** Run the controller beside the current one. Log what it would have done and change nothing.
3. **Canary.** Let it size a small, separate pool. Compare that pool with a matched one under the current autoscaler.
4. **Expand.** Increase its share of traffic only while the service target holds.

## When to stop
Hand control back to the conventional autoscaler if any of these happens:

- Fewer than 99% of requests are ready within 1 second for longer than the agreed period.
- The fallback is in control for most of a day. The forecast is then adding risk and no value.
- Savings at equal service are within 2%. A simpler system is worth more than that.

## What to watch
| Signal | Why | First response |
|---|---|---|
| Share ready within 1 second | The promise to customers | Raise the safety reserve |
| Requests waiting | Shows a shortage before the share moves | Check start-up failures and capacity |
| Spare browsers | Where avoidable money goes | Compare with the forecast |
| Fallback decisions, by reason | Shows a broken feed or a stale model | Fix the feed or retrain |
| Failed starts | A shortage that no forecast can solve | Check the browser image and hosts |

## Known risks
- **Surprise surges.** The model reacts well once a surge begins, but it cannot foresee one that nothing announces.
- **Retries.** Real clients retry after a failure, which can turn a shortage into a flood. The simulator does not model this.
- **Feedback.** Faster service may attract more use. The simulator assumes that demand does not depend on the policy.
- **Overload.** No autoscaler met the target when demand exceeded capacity. That needs admission control or more machines.
