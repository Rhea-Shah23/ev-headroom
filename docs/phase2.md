# Phase 2: AC demand by outside temperature

The SQL is `notebooks/02_ac_demand.sql`. The numbers here come from running that file in local Spark
on all 54 weeks (`python -m ev_headroom.phase2_check`), which also saves them in `docs/phase2/`.

Rhea also ran the Phase 2 version of the notebook on Databricks, on all 54 weeks. It flagged cars 537 and
545, and gave a PHEV p99 at 30 C and up of 6,080 W for all cars and 3,680 W without flagged cars, the same
as here. The notebook changed in Phase 3 to hide any p99 with too little data and to count untestable
cars. That version has not been run on Databricks yet.

## Decisions (Rhea)

- Rule A decides which AC signals to flag. Rules B and C are not used.
- A row counts for at most 60 s.
- A car with under 2 minutes stopped with the engine off is "not testable". It has not passed.
- Heating is a case study of the two main Leafs, not a fleet result.
- Added in Phase 3: p99 is shown only with at least 5 cars and 10 hours, and EVs keep p50 and p95 as a
  case study of two Leafs.

## Which cars can be used

| Status | Cars |
|---|---|
| Flagged | 537 and 545 |
| Not testable | 9 and 379, with half an hour of driving between them |
| Passed | The other 23 |

Cars that are not testable stay in the "without flagged" figures. Removing them as well changes no
p95 or p99 (one-off check).

## AC power

Watts, weighted by time, without flagged cars. The last column includes them.

| Type | Outside | Cars | Hours | p50 | p95 | p99 | p99 with flagged cars |
|---|---|---|---|---|---|---|---|
| PHEV | below 0 C | 20 | 88.3 | 0 | 0 | 100 | 6,160 |
| PHEV | 0 to 20 C | 22 | 296.1 | 0 | 280 | 520 | 6,120 |
| PHEV | 20 to 30 C | 21 | 160.2 | 0 | 1,000 | 1,500 | 6,200 |
| PHEV | 30 C and up | 17 | 33.2 | 600 | 2,760 | 3,680 | 6,080 |
| EV | below 0 C | 3 | 11.8 | 650 | 1,150 | hidden | hidden |
| EV | 0 to 20 C | 3 | 39.9 | 250 | 850 | hidden | hidden |
| EV | 20 to 30 C | 2 | 21.9 | 300 | 950 | hidden | hidden |
| EV | 30 C and up | 3 | 5.3 | 900 | 1,200 | hidden | hidden |

- Bad signals set the p99 in every PHEV temperature range. At 30 C and up that is car 537 alone, with 2%
  of the hours. Car 545 has no driving that hot. (Corrected in Phase 3: this first blamed both cars.)
- The EV rows are three cars of one model, and almost all of their hours come from two.
- EV p99 is hidden because there are only 3 cars. No PHEV range falls below the minimum on 54 weeks.
- `untestable_cars` in the saved table counts the cars that could not be tested.

## How much one car matters

PHEVs at 30 C and up, without flagged cars: p99 is 3,680 W. Leaving out any one of the 17 cars moves
it by 160 W at most, to between 3,520 W (without car 457) and 3,760 W.

That is steady, but the top 1% of 33 hours is only 20 minutes. Cars 457 and 569 supply 15 of those
minutes. Leaving out one car at a time does not show what happens without both, or how a different set
of cars would behave. [phase3.md](phase3.md) covers both.

## The 900 W heater reading

Stopped with the engine off, battery output minus AC is all that is left for the heater and
everything else. The table shows the median of what is left.

| Car | Heater reads 0 W | Heater reads exactly 900 W | Heater reads above 900 W |
|---|---|---|---|
| 457 | 538 W (43 min) | 534 W (192 min) | 2,056 W (38 min) |
| 550 | 547 W (1 min) | 507 W (41 min) | 1,355 W (6 min) |
| 569 | 438 W (194 min) | 444 W (66 min) | 2,072 W (81 min) |

At a reading of 900 W, less than 900 W is left for 86% to 92% of the time, and what is left is about
the same as with the heater at 0 W. So a steady 900 W is not being drawn. Higher readings do show up in
the battery, so those are at least partly real. Car 550 has too little 0 W time for that comparison to
mean much. Cars 492 and 536 read 900 W for only half a minute each.

## How the SQL was checked

- All 345 values match the Python functions on 54 weeks, within the rounding of the SQL.
- CI runs the notebook on made-up cars. The SQL was broken on purpose in six ways, and a test failed
  each time.
- The SQL and the Python were both written by Claude, so a shared misunderstanding would not show up.
