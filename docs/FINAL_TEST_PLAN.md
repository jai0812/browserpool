# Plan for the final test

Written on 2026-12-24, before any held-out data was read. **Status: approved by Jai on 2026-12-24, before the data was opened.**

Machine-readable version: [configs/final-test.yaml](../configs/final-test.yaml). Frozen settings: [configs/final-policies.yaml](../configs/final-policies.yaml).

## Question
On demand that nothing has seen, does a policy that acts on forecasts cost less than the best conventional policy, without worse service?

## Data
| | Known scenarios (W01–W14) | Unseen family (W15) |
|---|---|---|
| Seeds | 101 to 110 | 201 to 205 |
| Days | 45 to 56 | 45 to 56 |
| Settings | Tuned per scenario in Phase 4 | One general setting per policy |

W15 has an evening peak in Tokyo time, busy weekends, half-hour surges and small jobs every four hours. No policy has been compared on it.

## What is frozen
- **Settings:** those chosen on tuning seeds 11, 17 and 23 in run `predictive-validation-984841e92ed0`. Nothing is tuned again.
- **The two policies compared in each scenario:** the cheapest conventional and the cheapest predictive policy that met the targets on those seeds.
- **General settings for W15:** for each policy, the setting that met the targets in most scenarios, then the cheapest.
- **Learning data:** forecasts retrain daily on the 28 days before. The timetable learns from the 28 days just before the test, days 17 to 45.

## What is measured
The change in cost above cold start (ADR-009), in two ways:
1. **As tuned:** both policies with their frozen settings.
2. **At equal service:** both policies replayed at every reserve setting in the plan, and compared where exactly 99% of requests are ready within 1 second. On a seed where 99% is out of range, they are compared at the service the conventional policy gave.

Total cost and service are always shown beside them.

## Claims
| Finding | Rule |
|---|---|
| Cheaper | Both intervals lie wholly below zero, and service is at most 0.5 points lower |
| Goal met | As above, and both intervals lie wholly beyond a 15% saving |
| Dearer | Both intervals lie wholly above zero |
| Practically the same | Both intervals lie wholly within 2% of zero |
| Partly cheaper | Only one of the two intervals is below zero; the report says which |
| No clear difference | Anything else |

- **Primary scenarios:** scheduled batches (W03), random surges (W04) and combined (W14), where validation showed clear savings. Their intervals are 98.3%, so that all three hold together with 95% confidence.
- **Everything else is exploratory,** with 95% intervals. The average over all scenarios with reachable targets is reported too, so that wins cannot be picked out.
- **Intervals** treat each seed as one observation (Student's t).

## Expectation
From validation and the rehearsal, the 15% goal should be met on random surges. Batches and combined demand saved 10 to 14%, so they will probably save money but miss the goal. The goal stays at 15% regardless.

## Rules
- The held-out data is opened once. The program records each opening in `configs/held-out-openings.json` and refuses a different plan afterwards.
- Every scenario is reported, including failures and W12, where no policy can meet the targets.
- If a bug is found afterwards, the original result stays published beside any corrected one.

## What the rehearsal changed
The whole plan was run on seeds 31, 37, 41 and 43, days 34 to 45, which had been used or were free to use ([results](results/final-test-rehearsal.md)). Two rules were added afterwards, before the held-out data was read:
- **Comparing where 99% is out of range.** On one random-surge seed two surges overlapped and demand reached 1,215 requests in a minute, more than the 300-browser limit can serve. No policy could reach 99%, so the first rule gave no answer. Under the added rule it gives one. On seeds where both rules work, they differ by at most 4 points.
- **Practically the same.** Differences of about 1% were being called wins.

No policy or setting was changed.

## Known limits
- Days 45 to 56 come after the changes in W05 and W09 (day 30), so this test does not cover the moment of change. E10 does.
- The timetable is not refreshed during the 11 days, while models retrain daily. Demand patterns do not change in that period.
- Demand is synthetic and prices are assumed.

## Command
```bash
browserpool final-test --workers 8 --open-held-out
```
