{{title BrowserPool: a simple guide}}
{{subtitle Can a computer guess when people will need a web browser, and save money by being ready?}}
{{byline Jai Sharma, 25 December 2026. For readers with no technical background.}}

> **The short answer:** sometimes. When demand came in sudden rushes, guessing ahead cut the waste by more than a third. When demand was smooth, it made almost no difference. All of this was tested in a computer simulation, not with real customers.

# What problem does this solve?
Many online tools quietly use a web browser running on a computer far away. For example, a tool might open a website, fill in a form or take a picture of a page for you.

Each person gets a fresh browser, and it is thrown away afterwards. This keeps one person's information away from the next.

Starting a fresh browser takes time. In this project it usually takes 2 seconds, but now and then 8 seconds or more. That is a long wait for a computer. The fix is to have a few browsers started and waiting.

**Think of a taxi rank.** If too few taxis are waiting, people queue. If too many are waiting, drivers are paid to sit still. The hard part is knowing how many you need a minute from now.

![Too few ready browsers means waiting, and too many means waste.](../figures/problem.png)

# What was built?
BrowserPool is a computer program that plays out this situation again and again, like a flight simulator for browser pools. It has four parts:

- **A demand maker.** It invents realistic patterns of people arriving: busy afternoons, sudden rushes, jobs that start at 9 o'clock.
- **A simulator.** It plays out every arrival, start-up, wait and failure, and adds up the cost.
- **Ordinary rules.** These choose how many browsers to keep ready by looking at what just happened, or by following a timetable.
- **Smart rules.** These use machine learning, which means learning patterns from past days, to guess what is about to happen.

Then every rule faces exactly the same crowd, and we compare them.

![Six of the invented patterns. Some are smooth, and others have sharp rushes.](../figures/demand.png)

# What does it look like in action?
The picture below shows one sudden rush. The top part shows people arriving. The bottom part shows how many browsers are ready.

The ordinary rule (blue) reacts late and then keeps far too many browsers after the rush is over. The smart rule (orange) adds browsers during the rush and stops sooner. The blue hump is wasted money.

![One rush, handled by an ordinary rule and a smart rule.](../figures/surge.png)

# What did we find?
## Guessing ahead helped with rushes
Most of the bill pays for browsers that people are really using. No rule can avoid that. So we look at the **avoidable cost**: the extra money spent to be ready in time.

| Kind of demand | Avoidable cost saved | Whole bill saved |
|---|---|---|
| Sudden rushes | 36.6% | 6.3% |
| Several effects mixed together | 13.8% | 2.3% |
| Jobs that start at set times | 10.1% | 1.8% |

**In plain money:** if the whole bill for sudden rushes were $100, the smart rule would bring it down to about $94.

The goal was to save 15% of the avoidable cost. It was reached on sudden rushes, but not on the other two.

## On most other demand it made little difference
Seven other patterns came out practically the same. One cost slightly more, two gave mixed answers, and in one there were simply too many people for any rule to cope. When people arrive smoothly, a simple rule already does nearly as well as possible.

![Each dot is one kind of demand. Dots further left mean bigger savings.](../figures/final_changes.png)

This matters. It tells a company when machine learning is worth the trouble, and when it is not.

# Does it still work if the assumptions change?
We changed one thing at a time, such as prices, start-up time or the number of people, and tuned every rule again.

![Dots left of zero mean the smart rule was cheaper at the same service. Long lines mean less certainty.](../figures/sensitivity.png)

- **Set-time jobs and mixed demand:** the saving held in 9 and 10 of 11 changes.
- **Sudden rushes:** less certain. The smart rule was cheaper in all 11 changes, but only 3 passed our stricter test, where both rules must serve people equally well. In one of the four simulated crowds, the rushes were nearly too big for the pool.
- **Smooth demand:** guessing ahead sometimes cost more.
- **Prices** hardly changed the percentages.

**The lesson:** the rules must be adjusted again when conditions change. With old settings and far fewer people, the smart rule missed its service target.

# How do we know the result is fair?
- **Same crowd for everyone.** Every rule faced identical arrivals.
- **No peeking.** The smart rules never saw the future. This was tested by scrambling the future and checking that nothing changed.
- **A sealed exam.** Part of the data was locked away. The plan was written first, then the data was opened once, like a sealed exam paper.
- **Failures count.** If someone gave up waiting, it counted against the rule.
- **Double checking.** Separate code worked out the final numbers again and agreed.

![The steps, in order. Nothing could be changed after the locked data was opened.](../figures/method.png)

# What if the guess is wrong?
A safety guard watches the smart rule. If its guesses are missing, too old or worse than a simple average, an ordinary rule takes over.

In one test, a smart rule could not keep up with a jump in demand. Without the guard, only 86.4% of people would have been served within one second. With it, 99.6% were.

![The guard kept service above the target.](../figures/guard.png)

# What about real browsers?
We also timed real Chrome browsers on one laptop. A fresh one was ready in about a third of a second. One that was already running took only 0.04 seconds.

That is faster than the 2 seconds used in the simulation, because a cloud service may also have to start a whole machine. **The lesson:** measure your own waiting time first. If starting is already fast, you may not need spare browsers.

# How was it done, day by day?
![The work, taken from the project's log.](../figures/timeline.png)

# What this does not prove
- **It is a simulation.** Real customers may behave differently.
- **The prices are assumptions.** They are not any company's real prices.
- **Rushes can be too big.** On the sudden-rush pattern, neither rule quite reached the target of serving 99% of people within one second. Both came close, at about 98.5%.

# Words used in this guide
| Word | Meaning |
|---|---|
| Browser | The program used to view websites, such as Chrome or Safari |
| Browser pool | A group of browsers that are started and waiting |
| Autoscaler | The rule that decides how many to keep waiting |
| Forecast | A guess about the near future, based on the past |
| Machine learning | A computer finding patterns in past data |
| Simulation | Playing out a situation on a computer |
| Avoidable cost | The extra money spent to have browsers ready in time |

**Want more?** The second report explains the engineering and statistics. The third contains the complete record.
